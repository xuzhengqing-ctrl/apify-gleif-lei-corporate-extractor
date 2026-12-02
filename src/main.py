from __future__ import annotations

import asyncio
import re
from typing import Any
import httpx
from apify import Actor

LEI_RECORDS_URL = "https://api.gleif.org/api/v1/lei-records"


def clean_str(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def to_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(value.strip().replace(",", "")))
        except ValueError:
            return default
    return default


def normalize_date_ymd(value: Any) -> str:
    text = clean_str(value)
    if len(text) >= 10 and re.match(r"^\d{4}-\d{2}-\d{2}", text):
        return text[:10]
    return text


def format_address_block(addr: Any) -> tuple[str, str, str, str, str, str]:
    if not isinstance(addr, dict):
        return "", "", "", "", "", ""
    raw_lines = addr.get("addressLines")
    lines = [clean_str(x) for x in raw_lines if clean_str(x)] if isinstance(raw_lines, list) else []
    line_str = ", ".join(lines)
    city = clean_str(addr.get("city"))
    region = clean_str(addr.get("region"))
    postal = clean_str(addr.get("postalCode"))
    country = clean_str(addr.get("country")).upper()
    full_parts = [p for p in [line_str, city, region, postal, country] if p]
    return line_str, city, region, postal, country, ", ".join(full_parts)


def extract_str_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [clean_str(x) for x in raw if clean_str(x)]
    if isinstance(raw, str) and raw.strip():
        return [clean_str(raw)]
    return []


def transform_lei_record(item: dict[str, Any], matched_code: str = "") -> dict[str, Any]:
    attrs = item.get("attributes") if isinstance(item.get("attributes"), dict) else {}
    entity = attrs.get("entity") if isinstance(attrs.get("entity"), dict) else {}
    reg = attrs.get("registration") if isinstance(attrs.get("registration"), dict) else {}
    rels = item.get("relationships") if isinstance(item.get("relationships"), dict) else {}

    lei = clean_str(attrs.get("lei") or item.get("id")).upper()
    legal_name_obj = entity.get("legalName") if isinstance(entity.get("legalName"), dict) else {}
    legal_name = clean_str(legal_name_obj.get("name"))

    other_names: list[str] = []
    seen_names: set[str] = {legal_name.lower()} if legal_name else set()
    for field in ("otherNames", "transliteratedOtherNames"):
        entries = entity.get(field)
        if isinstance(entries, list):
            for entry in entries:
                if isinstance(entry, dict):
                    nm = clean_str(entry.get("name"))
                    if nm and nm.lower() not in seen_names:
                        seen_names.add(nm.lower())
                        other_names.append(nm)

    l_line, l_city, l_reg, l_zip, l_country, l_full = format_address_block(entity.get("legalAddress"))
    h_line, h_city, h_reg, h_zip, h_country, h_full = format_address_block(entity.get("headquartersAddress"))

    reg_at = entity.get("registeredAt") if isinstance(entity.get("registeredAt"), dict) else {}
    legal_form = entity.get("legalForm") if isinstance(entity.get("legalForm"), dict) else {}

    bics = extract_str_list(attrs.get("bic"))
    mics = extract_str_list(attrs.get("mic"))

    dp_links = (rels.get("direct-parent") or {}).get("links") if isinstance(rels.get("direct-parent"), dict) else {}
    up_links = (rels.get("ultimate-parent") or {}).get("links") if isinstance(rels.get("ultimate-parent"), dict) else {}
    dp_related = clean_str(dp_links.get("related")) if isinstance(dp_links, dict) else ""
    up_related = clean_str(up_links.get("related")) if isinstance(up_links, dict) else ""

    return {
        "lei": lei,
        "legalName": legal_name,
        "otherNames": other_names[:10],
        "entityStatus": clean_str(entity.get("status")).upper(),
        "entityCategory": clean_str(entity.get("category")).upper(),
        "entitySubCategory": clean_str(entity.get("subCategory")).upper(),
        "legalFormCode": clean_str(legal_form.get("id")),
        "legalFormOther": clean_str(legal_form.get("other")),
        "jurisdiction": clean_str(entity.get("jurisdiction")).upper(),
        "registrationAuthorityId": clean_str(reg_at.get("id")),
        "registrationAuthorityEntityId": clean_str(entity.get("registeredAs")),
        "entityCreationDate": normalize_date_ymd(entity.get("creationDate")),
        "legalAddressLine": l_line,
        "legalCity": l_city,
        "legalRegion": l_reg,
        "legalPostalCode": l_zip,
        "legalCountry": l_country,
        "legalAddressFull": l_full,
        "hqAddressLine": h_line,
        "hqCity": h_city,
        "hqRegion": h_reg,
        "hqPostalCode": h_zip,
        "hqCountry": h_country,
        "hqAddressFull": h_full,
        "registrationStatus": clean_str(reg.get("status")).upper(),
        "corroborationLevel": clean_str(reg.get("corroborationLevel")).upper(),
        "initialRegistrationDate": normalize_date_ymd(reg.get("initialRegistrationDate")),
        "lastUpdateDate": normalize_date_ymd(reg.get("lastUpdateDate")),
        "nextRenewalDate": normalize_date_ymd(reg.get("nextRenewalDate")),
        "managingLou": clean_str(reg.get("managingLou")).upper(),
        "bicCodes": bics[:15],
        "bicSummary": ", ".join(bics[:5]),
        "micCodes": mics[:15],
        "hasDirectParent": bool(dp_related),
        "hasUltimateParent": bool(up_related),
        "directParentLei": "",
        "directParentName": "",
        "ultimateParentLei": "",
        "ultimateParentName": "",
        "matchedInputCode": matched_code,
        "gleifUrl": f"https://search.gleif.org/#/record/{lei}" if lei else "",
        "_directParentUrl": dp_related,
        "_ultimateParentUrl": up_related,
    }


async def fetch_gleif_json(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    for attempt in range(1, 4):
        try:
            resp = await client.get(url, params=params)
            if resp.status_code in {400, 404}:
                return None
            if resp.status_code == 429:
                await asyncio.sleep(5.0 * attempt)
                continue
            if resp.status_code in {500, 502, 503, 504}:
                await asyncio.sleep(2.0 * attempt)
                continue
            resp.raise_for_status()
            payload = resp.json()
            return payload if isinstance(payload, dict) else None
        except Exception as exc:
            if attempt == 3:
                Actor.log.warning(f"GLEIF API request failed on {url}: {exc}")
                return None
            await asyncio.sleep(1.5 * attempt)
    return None


def extract_parent_pair(payload: dict[str, Any] | None) -> tuple[str, str]:
    if not isinstance(payload, dict):
        return "", ""
    data = payload.get("data")
    if not isinstance(data, dict):
        return "", ""
    attrs = data.get("attributes") if isinstance(data.get("attributes"), dict) else {}
    entity = attrs.get("entity") if isinstance(attrs.get("entity"), dict) else {}
    ln = entity.get("legalName") if isinstance(entity.get("legalName"), dict) else {}
    p_lei = clean_str(attrs.get("lei") or data.get("id")).upper()
    p_name = clean_str(ln.get("name"))
    return p_lei, p_name


async def enrich_parents(client: httpx.AsyncClient, records: list[dict[str, Any]]) -> None:
    targets = [r for r in records if r.get("_directParentUrl") or r.get("_ultimateParentUrl")][:25]
    for rec in targets:
        dp_url = rec.get("_directParentUrl") or ""
        up_url = rec.get("_ultimateParentUrl") or ""
        if dp_url:
            dp_payload = await fetch_gleif_json(client, dp_url)
            rec["directParentLei"], rec["directParentName"] = extract_parent_pair(dp_payload)
            await asyncio.sleep(0.35)
        if up_url:
            if up_url == dp_url and rec["directParentLei"]:
                rec["ultimateParentLei"] = rec["directParentLei"]
                rec["ultimateParentName"] = rec["directParentName"]
            else:
                up_payload = await fetch_gleif_json(client, up_url)
                rec["ultimateParentLei"], rec["ultimateParentName"] = extract_parent_pair(up_payload)
                await asyncio.sleep(0.35)


def clean_code_list(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for entry in raw:
        code = re.sub(r"\s+", "", str(entry or "")).upper()
        if code and code not in seen:
            seen.add(code)
            out.append(code)
    return out


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        query = clean_str(actor_input.get("query"))
        search_scope = clean_str(actor_input.get("searchScope")) or "legalName"
        if search_scope not in {"legalName", "fulltext"}:
            search_scope = "legalName"

        country = clean_str(actor_input.get("country")).upper()
        entity_category = clean_str(actor_input.get("entityCategory")).upper() or "ALL"
        reg_status = clean_str(actor_input.get("registrationStatus")).upper() or "ISSUED"
        entity_status = clean_str(actor_input.get("entityStatus")).upper() or "ACTIVE"
        parent_lei_sub = re.sub(r"\s+", "", str(actor_input.get("parentLeiForSubsidiaries") or "")).upper()

        lei_codes = clean_code_list(actor_input.get("leiCodes"))
        bic_codes = clean_code_list(actor_input.get("bicCodes"))
        isin_codes = clean_code_list(actor_input.get("isinCodes"))

        include_parents = bool(actor_input.get("includeParentEntities", False))
        max_items = max(1, min(to_int(actor_input.get("maxItems"), 100), 2000))

        headers = {
            "User-Agent": "GLEIF-LEI-Corporate-Registry-Extractor/1.0",
            "Accept": "application/vnd.api+json",
        }

        records: list[dict[str, Any]] = []
        seen_leis: set[str] = set()
        total_available = 0

        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True, headers=headers) as client:
            if lei_codes or bic_codes or isin_codes:
                for i in range(0, len(lei_codes), 50):
                    chunk = lei_codes[i : i + 50]
                    payload = await fetch_gleif_json(
                        client,
                        LEI_RECORDS_URL,
                        params={"filter[lei]": ",".join(chunk), "page[size]": 200},
                    )
                    for item in (payload.get("data") if isinstance(payload, dict) else []) or []:
                        if isinstance(item, dict):
                            rec = transform_lei_record(item)
                            if rec["lei"] and rec["lei"] not in seen_leis:
                                seen_leis.add(rec["lei"])
                                rec["matchedInputCode"] = rec["lei"]
                                records.append(rec)
                    await asyncio.sleep(0.25)

                for i in range(0, len(bic_codes), 30):
                    chunk = bic_codes[i : i + 30]
                    payload = await fetch_gleif_json(
                        client,
                        LEI_RECORDS_URL,
                        params={"filter[bic]": ",".join(chunk), "page[size]": 200},
                    )
                    for item in (payload.get("data") if isinstance(payload, dict) else []) or []:
                        if isinstance(item, dict):
                            rec = transform_lei_record(item)
                            if rec["lei"] and rec["lei"] not in seen_leis:
                                seen_leis.add(rec["lei"])
                                matched_bics = [b for b in rec["bicCodes"] if b in set(chunk)]
                                rec["matchedInputCode"] = matched_bics[0] if matched_bics else ""
                                records.append(rec)
                    await asyncio.sleep(0.25)

                for isin in isin_codes[: max_items]:
                    if len(records) >= max_items:
                        break
                    payload = await fetch_gleif_json(
                        client,
                        LEI_RECORDS_URL,
                        params={"filter[isin]": isin, "page[size]": 10},
                    )
                    for item in (payload.get("data") if isinstance(payload, dict) else []) or []:
                        if isinstance(item, dict):
                            rec = transform_lei_record(item, matched_code=isin)
                            dedup_key = f"{rec['lei']}:{isin}"
                            if rec["lei"] and dedup_key not in seen_leis:
                                seen_leis.add(dedup_key)
                                records.append(rec)
                    await asyncio.sleep(1.05)

                total_available = len(records)
            else:
                base_params: dict[str, Any] = {}
                if parent_lei_sub:
                    base_params["filter[ownedBy]"] = parent_lei_sub
                else:
                    if query:
                        if search_scope == "fulltext":
                            base_params["filter[fulltext]"] = query
                        else:
                            base_params["filter[entity.legalName]"] = query
                    if country and len(country) == 2:
                        base_params["filter[entity.legalAddress.country]"] = country
                    if entity_category != "ALL":
                        base_params["filter[entity.category]"] = entity_category
                    if reg_status != "ALL":
                        base_params["filter[registration.status]"] = reg_status
                    if entity_status != "ALL":
                        base_params["filter[entity.status]"] = entity_status
                    if not base_params:
                        base_params["filter[entity.legalAddress.country]"] = "US"
                        base_params["filter[registration.status]"] = "ISSUED"

                page_size = min(200, max_items)
                max_pages = min(20, (max_items + page_size - 1) // page_size + 1)

                for page_num in range(1, max_pages + 1):
                    params = {
                        **base_params,
                        "page[number]": page_num,
                        "page[size]": page_size,
                    }
                    payload = await fetch_gleif_json(client, LEI_RECORDS_URL, params=params)
                    if not payload:
                        break

                    if page_num == 1:
                        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
                        pag = meta.get("pagination") if isinstance(meta.get("pagination"), dict) else {}
                        total_available = to_int(pag.get("total"), 0)

                    rows = payload.get("data")
                    if not isinstance(rows, list) or not rows:
                        break

                    for item in rows:
                        if not isinstance(item, dict):
                            continue
                        rec = transform_lei_record(item)
                        if not rec["lei"] or rec["lei"] in seen_leis:
                            continue
                        seen_leis.add(rec["lei"])
                        records.append(rec)
                        if len(records) >= max_items:
                            break

                    links = payload.get("links") if isinstance(payload.get("links"), dict) else {}
                    if len(records) >= max_items or not links.get("next") or len(rows) < page_size:
                        break
                    await asyncio.sleep(0.35)

            final_records = records[:max_items]
            if include_parents and final_records:
                await enrich_parents(client, final_records)

        for rec in final_records:
            rec.pop("_directParentUrl", None)
            rec.pop("_ultimateParentUrl", None)

        chunk_size = 200
        for i in range(0, len(final_records), chunk_size):
            await Actor.push_data(final_records[i : i + chunk_size])

        Actor.log.info(
            f"Extraction complete: total_matches={total_available}, exported={len(final_records)} GLEIF LEI corporate records."
        )
