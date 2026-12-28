"""Matched score/rank comparison with the published SBERT DEV weights."""

from scripts.conference_recommendation.stage2.run import EXTRACTORS, sources

from .extra import (
    BASE,
    OUT,
    PAPERS,
    RELEASE,
    b,
    evaluate,
    historical,
    prepare,
    save,
    vectors,
)


def main():
    model = "sentence-bert"
    selected = historical(model)
    release = b.load_release(RELEASE)
    release["eval_queries"] = [x for x in release["eval_queries"] if x["split"] == "test"]
    for name, source in sources(EXTRACTORS).items():
        dest = OUT / "stage2" / (name + ".json")
        if dest.exists():
            continue
        old = b._read_json(BASE / "results/stage2" / model / (name + ".json"))
        if old["source"]["papers_sha256"] != b._sha256(source) or old["selected"] != selected:
            raise ValueError("Incompatible BO4/BF4 run")
        papers = b.load_papers(PAPERS)
        b.load_facets(source, papers)
        encoded = vectors(model, papers, 16, silver=False)
        if encoded[3]["checkpoint"] != old["checkpoint"]:
            raise ValueError("Encoder differs from archived run")
        _, ranks = prepare(release, encoded)
        results = {m: evaluate(m, release["eval_queries"], ranks, selected) for m in ("BO8", "BF7")}
        save(
            dest,
            {
                "model": model,
                "extractor": name,
                "source": old["source"],
                "weights": selected,
                "results": results,
            },
        )
        print(name, flush=True)


if __name__ == "__main__":
    main()
