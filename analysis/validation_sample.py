
import glob
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aquafair.loaders import iter_records      # noqa: E402
from aquafair.scoring import score_layer       # noqa: E402

SEED, N = 20261215, 50


def main(corpus_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    recs = [r for f in sorted(glob.glob(os.path.join(corpus_dir, "*.xml"))) for r in iter_records(f)]
    random.seed(SEED)
    sample = random.sample(recs, N)
    lines = []
    for n, r in enumerate(sample, 1):
        lines.append(f"### {n} {r.accession} (package {r.package})")
        for k, vals in r.attributes.items():
            for v in vals:
                if not v.injected:
                    lines.append(f"  {r.original_names.get(k, k)} = {v.text}")
        for i in score_layer(r, "aquafair")["items"]:
            extra = f" [{i['matched_attribute']} = {i['value']}]" if i["status"] == "pass" else \
                    (f" ({i['failure_class']})" if i["status"] == "fail" else "")
            lines.append(f"  >> {i['id']}: {i['status']}{extra}")
    Path(out_dir, "sample_50.txt").write_text("\n".join(lines) + "\n")
    print(f"{N} records written to {out_dir}/sample_50.txt")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "results/validation")
