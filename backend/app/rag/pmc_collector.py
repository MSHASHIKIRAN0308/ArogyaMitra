"""
Official PMC Open Access Pilot Collector (Stage 4C).

Uses ONLY officially supported PMC retrieval methods:
1. NCBI E-Utilities (esearch.fcgi) to discover PMCIDs matching the OA + CC BY/CC0 query.
2. PMC Cloud Service on AWS S3 (https://pmc-oa-opendata.s3.amazonaws.com/) to inspect
   per-version JSON metadata and download JATS XML + JSON metadata.

Does NOT scrape PMC web pages, does NOT download the full collection, and does NOT
ingest into Supabase.
"""

from __future__ import annotations

import csv
import json
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
S3_BASE_URL = "https://pmc-oa-opendata.s3.amazonaws.com"
S3_XML_NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

DEFAULT_SEARCH_TERM = (
    '(nutrition[Title/Abstract] OR "public health"[Title/Abstract] OR "disease prevention"[Title/Abstract]) '
    'AND "open access"[filter] '
    "AND 2015:2026[dp]"
)


def normalize_license(raw: Optional[str]) -> Optional[str]:
    """
    Normalize a license string and return 'CC BY' or 'CC0' if strictly permitted,
    or None if it is another license (e.g., CC BY-NC, CC BY-ND, TDM, unknown).
    """
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw.strip().upper()).replace("-", " ")
    # Accept CC0 / CC 0 (e.g., CC0 1.0)
    if cleaned == "CC0" or cleaned.startswith("CC0 ") or cleaned.startswith("CC 0"):
        return "CC0"
    # Accept CC BY (e.g., CC BY, CC BY 4.0, CC BY 3.0) but reject NC / ND / SA variants
    if cleaned == "CC BY" or re.match(r"^CC BY\s+\d+(\.\d+)?$", cleaned):
        return "CC BY"
    return None


def verify_jats_license(xml_bytes: bytes) -> Tuple[Optional[str], str]:
    """
    Inspect JATS XML <permissions>/<license> and <pub-date> directly.
    Returns (normalized_license, publication_date).
    """
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return None, ""

    # Extract publication date from front/article-meta/pub-date
    pub_date = ""
    for pd in root.findall(".//article-meta/pub-date"):
        year = (pd.findtext("year") or "").strip()
        month = (pd.findtext("month") or "").strip().zfill(2) if pd.findtext("month") else ""
        day = (pd.findtext("day") or "").strip().zfill(2) if pd.findtext("day") else ""
        if year:
            parts = [year]
            if month:
                parts.append(month)
                if day:
                    parts.append(day)
            pub_date = "-".join(parts)
            break

    # Extract license from <license> element attributes or text
    for lic in root.findall(".//article-meta/permissions/license"):
        lic_type = lic.attrib.get("license-type", "")
        xlink_href = ""
        for k, v in lic.attrib.items():
            if k.endswith("href"):
                xlink_href = v
        lic_text = " ".join(lic.itertext())

        for candidate in (lic_type,):
            norm = normalize_license(candidate)
            if norm:
                return norm, pub_date

        # Check URL patterns such as creativecommons.org/licenses/by/4.0/ or publicdomain/zero/1.0/
        href_lower = xlink_href.lower()
        if "creativecommons.org/publicdomain/zero" in href_lower:
            return "CC0", pub_date
        if re.search(r"creativecommons\.org/licenses/by/\d", href_lower):
            return "CC BY", pub_date

        text_upper = re.sub(r"\s+", " ", lic_text.upper())
        if "CREATIVE COMMONS ZERO" in text_upper or "CC0" in text_upper:
            return "CC0", pub_date
        if "CREATIVE COMMONS ATTRIBUTION" in text_upper and not any(
            disallowed in text_upper for disallowed in ("NONCOMMERCIAL", "NON-COMMERCIAL", "NO DERIVATIVES", "NODERIVS", "SHAREALIKE", "SHARE-ALIKE")
        ):
            return "CC BY", pub_date

    return None, pub_date


def _is_truthy(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in {"yes", "true", "1"}
    return False


def _s3_url_to_https(url: str) -> str:
    """Convert s3://pmc-oa-opendata/... URLs to https://pmc-oa-opendata.s3.amazonaws.com/..."""
    if url.startswith("s3://pmc-oa-opendata/"):
        key = url[len("s3://pmc-oa-opendata/") :]
        return f"{S3_BASE_URL}/{key}"
    return url


def run_pmc_pilot(
    output_dir: Path,
    max_articles: int = 50,
    search_retmax: int = 90,
) -> Dict[str, Any]:
    """Run the Stage 4C PMC Open Access pilot collection."""
    xml_dir = output_dir / "xml"
    meta_dir = output_dir / "metadata"
    xml_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)

    manifest_entries: List[Dict[str, Any]] = []
    downloaded_count = 0
    rejected_count = 0
    error_count = 0
    license_counts: Dict[str, int] = {}

    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        # Step 1: Discover candidate PMCIDs via E-Utilities esearch
        esearch_resp = client.get(
            ESEARCH_URL,
            params={
                "db": "pmc",
                "term": DEFAULT_SEARCH_TERM,
                "retmax": search_retmax,
                "retmode": "json",
                "sort": "pub_date",
            },
        )
        esearch_resp.raise_for_status()
        id_list: List[str] = esearch_resp.json().get("esearchresult", {}).get("idlist", [])

        for raw_id in id_list:
            if downloaded_count >= max_articles:
                break

            pmcid = f"PMC{raw_id}" if not str(raw_id).startswith("PMC") else str(raw_id)
            source_url = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"

            # Respect NCBI/AWS polite rate limits
            time.sleep(0.25)

            # Step 2: List versions in pmc-oa-opendata S3 bucket
            try:
                list_resp = client.get(
                    f"{S3_BASE_URL}/",
                    params={"list-type": "2", "prefix": f"{pmcid}.", "delimiter": "/"},
                )
                list_resp.raise_for_status()
                s3_root = ET.fromstring(list_resp.text)
                prefixes = [
                    p.text.rstrip("/")
                    for p in s3_root.findall(".//s3:CommonPrefixes/s3:Prefix", S3_XML_NS)
                    if p.text
                ]
            except Exception as exc:
                error_count += 1
                manifest_entries.append({
                    "pmcid": pmcid,
                    "title": "",
                    "source_url": source_url,
                    "license": "",
                    "publication_date": "",
                    "download_status": f"error: s3 list failed ({type(exc).__name__})",
                    "formats": [],
                })
                continue

            if not prefixes:
                rejected_count += 1
                manifest_entries.append({
                    "pmcid": pmcid,
                    "title": "",
                    "source_url": source_url,
                    "license": "",
                    "publication_date": "",
                    "download_status": "rejected: not present in pmc-oa-opendata S3 bucket",
                    "formats": [],
                })
                continue

            # Evaluate versions (prefer non-manuscript published version)
            chosen_meta: Optional[Dict[str, Any]] = None
            chosen_version_id: Optional[str] = None
            last_rejection = "no eligible version found"

            for version_id in prefixes:
                try:
                    meta_resp = client.get(f"{S3_BASE_URL}/metadata/{version_id}.json")
                    if meta_resp.status_code != 200:
                        last_rejection = f"metadata HTTP {meta_resp.status_code}"
                        continue
                    meta = meta_resp.json()
                except Exception as exc:
                    last_rejection = f"metadata error ({type(exc).__name__})"
                    continue

                if not _is_truthy(meta.get("is_pmc_openaccess")):
                    last_rejection = "not in PMC Open Access Subset"
                    continue
                if _is_truthy(meta.get("is_manuscript")):
                    last_rejection = "author manuscript (not published journal article)"
                    continue
                if _is_truthy(meta.get("is_retracted")):
                    last_rejection = "retracted article"
                    continue

                norm_lic = normalize_license(meta.get("license_code"))
                if norm_lic not in ("CC BY", "CC0"):
                    last_rejection = f"license '{meta.get('license_code')}' is not CC BY or CC0"
                    continue

                chosen_meta = meta
                chosen_version_id = version_id
                break

            if not chosen_meta or not chosen_version_id:
                rejected_count += 1
                manifest_entries.append({
                    "pmcid": pmcid,
                    "title": "",
                    "source_url": source_url,
                    "license": "",
                    "publication_date": "",
                    "download_status": f"rejected: {last_rejection}",
                    "formats": [],
                })
                continue

            # Step 3: Download JATS XML and cross-verify license inside XML
            xml_url = _s3_url_to_https(chosen_meta.get("xml_url") or f"{S3_BASE_URL}/{chosen_version_id}/{chosen_version_id}.xml")
            try:
                xml_resp = client.get(xml_url)
                xml_resp.raise_for_status()
                xml_bytes = xml_resp.content
            except Exception as exc:
                error_count += 1
                manifest_entries.append({
                    "pmcid": pmcid,
                    "title": chosen_meta.get("title", ""),
                    "source_url": source_url,
                    "license": chosen_meta.get("license_code", ""),
                    "publication_date": "",
                    "download_status": f"error: xml download failed ({type(exc).__name__})",
                    "formats": [],
                })
                continue

            jats_lic, pub_date = verify_jats_license(xml_bytes)
            json_lic = normalize_license(chosen_meta.get("license_code"))
            if jats_lic not in ("CC BY", "CC0") or jats_lic != json_lic:
                rejected_count += 1
                manifest_entries.append({
                    "pmcid": pmcid,
                    "title": chosen_meta.get("title", ""),
                    "source_url": source_url,
                    "license": f"JSON:{json_lic} / JATS:{jats_lic}",
                    "publication_date": pub_date,
                    "download_status": "rejected: JATS XML license mismatch or unverifiable",
                    "formats": [],
                })
                continue

            # Save JATS XML & JSON metadata
            xml_path = xml_dir / f"{chosen_version_id}.xml"
            meta_path = meta_dir / f"{chosen_version_id}.json"
            xml_path.write_bytes(xml_bytes)
            meta_path.write_text(json.dumps(chosen_meta, indent=2, ensure_ascii=False), encoding="utf-8")

            downloaded_count += 1
            license_counts[json_lic] = license_counts.get(json_lic, 0) + 1
            manifest_entries.append({
                "pmcid": pmcid,
                "version_id": chosen_version_id,
                "title": chosen_meta.get("title", ""),
                "source_url": source_url,
                "license": json_lic,
                "publication_date": pub_date,
                "download_status": "downloaded",
                "formats": ["JATS XML", "JSON metadata"],
                "xml_file": f"xml/{chosen_version_id}.xml",
                "metadata_file": f"metadata/{chosen_version_id}.json",
            })

    summary = {
        "search_candidates": len(id_list),
        "downloaded": downloaded_count,
        "rejected": rejected_count,
        "errors": error_count,
        "license_breakdown": license_counts,
        "entries": manifest_entries,
    }

    (output_dir / "manifest.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    csv_path = output_dir / "manifest.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["pmcid", "title", "source_url", "license", "publication_date", "download_status"],
        )
        writer.writeheader()
        for row in manifest_entries:
            writer.writerow({k: row.get(k, "") for k in writer.fieldnames})

    return summary


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[3]
    out = project_root / "datasets" / "PMC_OA"
    result = run_pmc_pilot(out, max_articles=50, search_retmax=120)
    print(
        f"Candidates: {result['search_candidates']}, "
        f"Downloaded: {result['downloaded']}, "
        f"Rejected: {result['rejected']}, "
        f"Errors: {result['errors']}, "
        f"Licenses: {result['license_breakdown']}"
    )
