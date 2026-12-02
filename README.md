GLEIF Global LEI Corporate Registry and Ownership Extractor

Extract verified global corporate entity records directly from the official Global Legal Entity Identifier Foundation (GLEIF) public JSON:API v1. Covers over 2.5 million active and historical legal entities across 200+ jurisdictions with ISO 17442 LEI codes, official legal names, local business registry numbers, legal and headquarters addresses, entity status, LEI renewal dates, SWIFT BIC and ISIN code mappings, and optional direct and ultimate parent ownership resolution. Built for KYC/AML onboarding teams, fintech compliance engineers, corporate due diligence analysts, and B2B data enrichment pipelines.

Key Features

1. Global Corporate Registry Search: Filter verified legal entities by legal name or fulltext keyword, ISO 2-letter country code, entity category (General, Fund, Branch, Government), entity operating status, and LEI registration standing (Issued, Lapsed, Merged, Retired).
2. Financial Identifier Resolution (LEI, SWIFT BIC, ISIN): Batch-verify 20-character LEI codes, map SWIFT BIC codes to parent legal entities, or resolve security ISIN codes directly to corporate issuers.
3. Corporate Ownership Tree & Subsidiaries: List all consolidated child subsidiaries owned by any parent LEI via parentLeiForSubsidiaries, or enable includeParentEntities to resolve direct and ultimate parent legal names and LEI codes.
4. Fast, Proxy-Free, and Rate-Limit Safe: Queries official CC0-licensed GLEIF JSON:API endpoints directly with zero API keys, zero browser overhead, and built-in rate-limit pacing.

Common Use Cases

1. KYC, AML & Vendor Onboarding Automation: Verify counterparty legal names, operating status, local registration authority IDs, and headquarters addresses across global jurisdictions.
2. Financial Operations & ISO 20022 Compliance: Enrich payment or portfolio tables by mapping SWIFT BIC codes and ISIN identifiers to active LEI records and checking for lapsed renewals.
3. Corporate Structure & M&A Research: Extract full subsidiary rosters for multinational holding companies and identify direct or ultimate parent entities.

Output Fields

Each exported record includes: lei, legalName, otherNames, entityStatus, entityCategory, entitySubCategory, legalFormCode, legalFormOther, jurisdiction, registrationAuthorityId, registrationAuthorityEntityId, entityCreationDate, legalAddressLine, legalCity, legalRegion, legalPostalCode, legalCountry, legalAddressFull, hqAddressLine, hqCity, hqRegion, hqPostalCode, hqCountry, hqAddressFull, registrationStatus, corroborationLevel, initialRegistrationDate, lastUpdateDate, nextRenewalDate, managingLou, bicCodes, bicSummary, micCodes, hasDirectParent, hasUltimateParent, directParentLei, directParentName, ultimateParentLei, ultimateParentName, matchedInputCode, gleifUrl.
