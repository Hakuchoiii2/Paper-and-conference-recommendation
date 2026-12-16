"""Shared data, encoders and evaluation. Selection belongs to stage1 only."""
import json
from pathlib import Path

import numpy as np
from data.exp_b.multifacet_v1.ranking import run as expb

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SHARED = DATA / "shared_facets"
SPLIT = (DATA / "conference_recommendation_dataset/5_mapping_reviewed/splits"
         / "temporal_2015_2016_2019_clean_validated_silver_v1")
OUTPUT = ROOT / "results/conference_multifacet_v1"
FACETS = expb.FACETS
MODELS = ("tfidf", "sentence-bert", "specter2")
FIELDS = ("full", *FACETS)
REFERENCE = SHARED / "validated_silver/validated_silver.jsonl"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    temp.replace(path)


def fingerprint():
    manifest = expb._read_json(SPLIT / "manifest.json")
    for name, expected in manifest["sha256"].items():
        if expb._sha256(SPLIT / name) != expected:
            raise ValueError(f"Split checksum mismatch: {name}")
    if expb._sha256(REFERENCE) != manifest["reference_sha256"]:
        raise ValueError("Validated Silver differs from split manifest")
    return {"split": SPLIT.name, "manifest": expb._sha256(SPLIT / "manifest.json"),
            "reference": manifest["reference_sha256"], "exp_b": expb._sha256(Path(expb.__file__)),
            "common": expb._sha256(Path(__file__))}


def dataset(source=REFERENCE):
    train, test = [expb._read_jsonl(SPLIT / name) for name in ("train.jsonl", "test.jsonl")]
    catalog = sorted(r["conference_id"] for r in expb._read_jsonl(SPLIT / "conference_catalog.jsonl"))
    rows = train + test
    ids = {r["paper_id"] for r in rows}
    if (len(train), len(test), len(ids), len(set(catalog))) != (602, 168, 770, 30):
        raise ValueError("Unexpected split size or duplicate ID")
    if set(catalog) != {r["conference_id"] for r in train} or any(
            r["conference_id"] not in catalog for r in test):
        raise ValueError("Unknown venue")
    # Exp B appends supporting evidence from the original 4,210-row file.
    papers = expb.load_papers(DATA / "exp_b/data_preparation/input/papers.jsonl")
    expb.load_facets(source, papers)
    raw = {r["paper_id"]: r for r in expb._read_jsonl(source)}
    for row in rows:
        pid = row["paper_id"]
        if papers[pid]["full"] != " ".join((row["title"] + " " + row["abstract"]).split()):
            raise ValueError(f"Split text mismatch: {pid}")
        if source == REFERENCE:
            if {f: "; ".join(row["facets"][f]) for f in FACETS} != raw[pid]["facets"]:
                raise ValueError(f"Split facets mismatch: {pid}")
        elif any(raw[pid][k] != row[k] for k in ("title", "abstract")):
            raise ValueError(f"Extractor text mismatch: {pid}")
    return train, test, catalog, {pid: papers[pid] for pid in sorted(ids)}


def encode(papers, model, batch_size, cache):
    if model == "tfidf":
        return None
    return expb.encode_vectors(papers, model, expb.DEFAULT_SBERT_MODEL,
                               expb.DEFAULT_SPECTER_ADAPTER, batch_size, cache_dir=cache)


def similarities(papers, ref, query, dense):
    """Return full cosine and five channels with Exp B pairwise fallback."""
    if dense is None:
        from sklearn.feature_extraction.text import TfidfVectorizer
        vectorizer = TfidfVectorizer(lowercase=True, ngram_range=(1, 1), min_df=1, norm="l2")
        vectorizer.fit([papers[i][f] for f in FIELDS for i in ref])

        def block(field, keys):
            x = vectorizer.transform([papers[i][field] for i in keys])
            return x, np.diff(x.indptr) > 0
    else:
        ids, vectors, masks, _ = dense
        index = {pid: i for i, pid in enumerate(ids)}

        def block(field, keys):
            idx = [index[i] for i in keys]
            return vectors[field][idx], np.asarray(masks[field])[idx]

    channels = []
    for field in FIELDS:
        x, a = block(field, query)
        y, b = block(field, ref)
        product = x @ y.T
        score = np.asarray(product.toarray() if hasattr(product, "toarray") else product, dtype=float)
        if field == "full":
            full = score
        else:
            channels.append(np.where(a[:, None] & b[None, :], score, full))
    return full, np.stack(channels)


def score(full, channels, config):
    if config["method"] == "BO1":
        return full
    w = config["weights"]
    facet = sum(w[f] * channels[i] for i, f in enumerate(FACETS))
    alpha = config.get("alpha", 0)
    return alpha * full + (1 - alpha) * facet


def aggregations():
    for k in (5, 10, 15, 20, 25, 30):
        yield dict(aggregation="sum_knn", k=k)
        for tau in (0.02, 0.05, 0.10, 0.20):
            yield dict(aggregation="temp_softmax", k=k, tau=tau)
            for power in (0.5, 1.0):
                yield dict(aggregation="prior_norm", k=k, tau=tau, prior_power=power)
    for m in (1, 2, 3):
        yield dict(aggregation="per_venue_top_m", m=m)


class Partition:
    def __init__(self, reference, queries, catalog, papers, dense):
        # Stable sort breaks ties by paper_id and then conference_id.
        reference = sorted(reference, key=lambda r: r["paper_id"])
        self.ids = [r["paper_id"] for r in queries]
        self.catalog = catalog
        self.labels = np.array([catalog.index(r["conference_id"]) for r in reference])
        self.truth = np.array([catalog.index(r["conference_id"]) for r in queries])
        self.groups = [np.flatnonzero(self.labels == i) for i in range(len(catalog))]
        self.counts = np.array([len(g) for g in self.groups])
        if not self.counts.all():
            raise ValueError("A reference fold has an empty venue")
        self.full, self.channels = similarities(
            papers, [r["paper_id"] for r in reference], self.ids, dense)

    def rankings(self, scores, configs):
        order = np.argsort(-scores, axis=1, kind="stable")[:, :30]
        vals = np.take_along_axis(scores, order, axis=1)
        labels = self.labels[order]
        n, v = len(scores), len(self.groups)
        bins = labels + v * np.arange(n)[:, None]
        local = None
        for cfg in configs:
            name = cfg["aggregation"]
            if name == "per_venue_top_m":
                if local is None:
                    local = [np.sort(scores[:, g], axis=1)[:, ::-1][:, :3] for g in self.groups]
                votes = np.column_stack([x[:, :cfg["m"]].mean(axis=1) for x in local])
            else:
                k = cfg["k"]
                weights = vals[:, :k]
                if name != "sum_knn":
                    weights = np.exp((weights - weights[:, :1]) / cfg["tau"])
                votes = np.bincount(bins[:, :k].ravel(), weights.ravel(), minlength=n*v).reshape(n, v)
                if name == "prior_norm":
                    votes /= self.counts ** cfg["prior_power"]
            yield np.argsort(-votes, axis=1, kind="stable")

    def metrics(self, ranking):
        ranks = (ranking == self.truth[:, None]).argmax(axis=1) + 1
        hits = ranks <= 3
        counts = np.bincount(self.truth)
        macro = (np.bincount(self.truth, weights=hits)[counts > 0] / counts[counts > 0]).mean()
        return {"hit@1": float((ranks == 1).mean()), "hit@3": float(hits.mean()),
                "hit@5": float((ranks <= 5).mean()), "mrr": float((1 / ranks).mean()),
                "macro_hit@3": float(macro)}

    def evaluate(self, config):
        ranking = next(self.rankings(score(self.full, self.channels, config), [config]))
        return {"config": config, "metrics": self.metrics(ranking),
                "predictions": {pid: [self.catalog[i] for i in row]
                                for pid, row in zip(self.ids, ranking)}}
