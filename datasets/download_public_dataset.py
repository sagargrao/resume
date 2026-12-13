"""
Downloads a clean, PII-free, Apache-2.0 licensed public dataset subset from HuggingFace:
  Dataset: 0xnbk/resume-domain-classifier-v1-en
  License: Apache 2.0
  Splits: Produces both multi-domain resume classification CSV and labelled resume-JD relevance pairs CSV.
"""
import csv
import hashlib
from pathlib import Path

import httpx

RAW_DIR = Path(__file__).resolve().parent / "raw"
HF_ROWS_URL = "https://datasets-server.huggingface.co/rows"
DATASET_ID = "0xnbk/resume-domain-classifier-v1-en"

TOP_DOMAINS = {
    "technology",
    "finance",
    "healthcare",
    "sales_marketing",
    "design",
    "legal",
    "manufacturing_operations",
    "education",
    "human_resources",
    "construction_real_estate",
}


def download_apache2_resume_dataset(max_pages: int = 15, page_size: int = 100) -> tuple[Path, Path]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    resumes_out = RAW_DIR / "hf_resume_domains_apache2.csv"
    pairs_out = RAW_DIR / "hf_jd_matching_pairs_apache2.csv"

    resume_rows = []
    pair_rows = []
    seen_resume_hashes = set()

    with httpx.Client(timeout=30.0) as client:
        for page in range(max_pages):
            offset = page * page_size
            resp = client.get(
                HF_ROWS_URL,
                params={
                    "dataset": DATASET_ID,
                    "config": "default",
                    "split": "validation",
                    "offset": offset,
                    "length": page_size,
                },
            )
            resp.raise_for_status()
            rows = resp.json().get("rows", [])
            if not rows:
                break

            for item in rows:
                rv = item["row"]
                full_text = str(rv.get("text", ""))
                if "[SEP]" not in full_text:
                    continue
                parts = full_text.split("[SEP]", 1)
                resume_text = parts[0].strip()
                jd_text = parts[1].strip()
                resume_domain = str(rv.get("resume_domain", "")).strip()
                job_domain = str(rv.get("job_domain", "")).strip()
                label = int(rv.get("label", 0))

                if len(resume_text) < 40 or len(jd_text) < 40:
                    continue

                # Save labelled JD-matching pair
                if len(pair_rows) < 400:
                    pair_rows.append({
                        "job_description": jd_text[:2500],
                        "resume_text": resume_text[:2500],
                        "label": label,
                        "resume_domain": resume_domain,
                        "job_domain": job_domain,
                        "dataset_source": "hf_0xnbk_apache2",
                    })

                # Save unique resume for domain classification
                if resume_domain in TOP_DOMAINS:
                    r_hash = hashlib.sha256(resume_text.lower().encode("utf-8")).hexdigest()[:16]
                    if r_hash not in seen_resume_hashes:
                        seen_resume_hashes.add(r_hash)
                        # Group key based on leading 60 chars to prevent near-template leakage
                        group_key = hashlib.md5(resume_text[:80].lower().encode("utf-8")).hexdigest()[:12]
                        resume_rows.append({
                            "resume_text": resume_text,
                            "category": resume_domain,
                            "source_group": group_key,
                            "dataset_source": "hf_0xnbk_apache2",
                        })

    with open(resumes_out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["resume_text", "category", "source_group", "dataset_source"])
        writer.writeheader()
        writer.writerows(resume_rows)

    with open(pairs_out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["job_description", "resume_text", "label", "resume_domain", "job_domain", "dataset_source"],
        )
        writer.writeheader()
        writer.writerows(pair_rows)

    return resumes_out, pairs_out


if __name__ == "__main__":
    r_path, p_path = download_apache2_resume_dataset()
    print(f"Saved Apache-2.0 resumes to: {r_path}")
    print(f"Saved Apache-2.0 JD pairs to: {p_path}")
