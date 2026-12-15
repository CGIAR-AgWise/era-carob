ERA × Carob agronomy and seasonal weather
================

<p class="project-partners">

<a href="https://alliancebioversityciat.org/"><img src="docs/partners/alliance.png" height="54" alt="Alliance of Bioversity International and CIAT"></a>
<a href="https://sfp.cgiar.org/"><img src="docs/partners/sfp.png" height="50" alt="CGIAR Sustainable Farming Science Program"></a>
<a href="https://www.iita.org/"><img src="docs/partners/iita.png" height="50" alt="International Institute of Tropical Agriculture"></a>
<a href="https://carob-data.org/"><img src="docs/partners/carob.png" height="62" alt="Carob"></a>
<a href="https://github.com/ERAgriculture"><img src="docs/partners/era.png" height="76" alt="Evidence for Resilient Agriculture"></a>
</p>

ERA × Carob brings [Evidence for Resilient
Agriculture](https://github.com/ERAgriculture) and
[Carob](https://github.com/carob-data) observations into one agronomic
dataset. Its climate component attaches rainfall and temperature for the
crop’s recorded growing season to each eligible observation. Users open
**`era-carob-climate.parquet`** once. The review build has 351 agronomic
and provenance fields plus 11 weather fields. Observations without
weather remain in the table.

Start with the [public ERA–Carob dataset on Hugging
Face](https://huggingface.co/datasets/CGIAR-SFP/era-carob). Download
**era-carob-climate.parquet** for 357,270 agronomic observations with
seasonal weather already attached where available. No account or manual
join is required. The examples use the **11 December 2026** snapshot.
The dataset card lists current files, source licences and citations.

**Quick start in R.** From a repository checkout, install `arrow` and
`digest` once, then run:

``` r
source("script/download_dataset.R")
observations <- arrow::read_parquet(download_era_carob())
dim(observations)  # 357270 rows, 362 columns
```

The helper downloads 9.72 MB and verifies its SHA-256. For daily weather
during trials, seasonal baselines and the production linkage table, see
the [four-file
guide](climate/docs/linkage-guide.md#find-the-latest-eracarob-dataset).

### Start here

| What you want to do | Where to start |
|----|----|
| Use the merged data | [Open the dataset guide (HTML)](https://cgiar-sustainable-farming.github.io/era-carob/climate/docs/linkage-guide.html) for the file layout, interpretation and limitations. [Explore one table in R Colab](https://colab.research.google.com/github/CGIAR-Sustainable-Farming/era-carob/blob/main/climate/colab/join_observation_climate.ipynb). |
| See the climate results | [Climate linkage report](https://cgiar-sustainable-farming.github.io/era-carob/climate/docs/climate_report.html): how climate was attached, the eleven weather values, papers and observations covered, and yields in dry, wet and hot seasons compared with normal seasons. |
| Look up a field | [Schema and dictionaries](docs/SF-003.md) covers the original fields, weather definitions, units and source mappings. |
| Reproduce the build | From the repository root, `make candidate` verifies the pinned archives and builds the observations. With the matching extraction, `make dataset CLIMATE_HANDOFF=/path/to/climate.parquet` validates the weather and writes the combined Parquet beside the candidate. [Dependencies and inputs](#build-and-inspect-the-candidate) · [Climate producer workflow](climate/README.md). |

### How the pieces fit

The pipeline (`script/` and `audit/`, SF-001) standardises each source
and preserves the original observation keys. Its climate component
(`climate/`, SF-007) groups eligible observations into site-seasons,
extracts weather once per season, then joins the validated features back
by source and row. The schema (SF-003) documents the resulting fields.
The R notebook is a worked example for dataset users. The Python
notebook illustrates the producer’s extraction step for one season.
[Explore one site-season in Python
Colab](https://colab.research.google.com/github/CGIAR-Sustainable-Farming/era-carob/blob/main/climate/colab/extract_site_season.ipynb)

This Sustainable Farming Science Program collaboration involves the
Alliance of Bioversity International and CIAT and IITA. Cedric Ngakou
developed the transformation and merge, Namita Joshi leads climate
integration, Oscar Bautista / IITA contributed to Carob, and Pete
Steward leads review and reporting. [Component
credits](audit/packages.json)

### Two deliverables, one repository and one CGSpace record

| Deliverable | Scope and primary files | Proposed review version | Reporting |
|:---|:---|:---|:---|
| **SF-001 — ERA × Carob data-to-model pipeline** | Transformation, merge and validation: `script/era_carob.R`, `script/era_carob_merge.R`, `script/agronomy.R`, `audit/build.R`, `audit/verify.R`, climate checks and fixtures. [Software manifest](audit/package-files.txt). | Software `0.1` (unpublished) | Alliance/Bioversity HLO 5.3 innovation development; Pete Steward reporting lead. |
| **SF-003 — ERA × Carob schema documentation** | Definitions, units, mappings, provenance, vocabulary decisions and documented snapshot: `report/field_dictionary.xlsx`, `.csv`, `report/era_carob_mapping.xlsx`, `script/era_field_sources.csv` and source-review ledgers. [Documentation guide](docs/SF-003.md) and [manifest](audit/schema-package-files.txt). | Documentation snapshot `0.1` (unpublished; included in shared record) | Linked knowledge product; Pete Steward reporting lead. |

Both deliverables are recorded due **15 December 2026**. SF-007 climate
enrichment is a component of SF-001, not an automatic additional
reported innovation.

The agreed publication plan uses **one GitHub repository and one shared
CGSpace record** for both deliverables. The record must describe and
provide access to the schema documentation for SF-003 and link to the
pipeline and validation evidence for SF-001. Reuse the same verified
handle in both reporting entries, with the relevant files/sections and
distinct claims identified. This is one innovation and its documentation
knowledge product, not two knowledge products or two datasets. Archive
the versioned software on Zenodo and link its DOI from the SFP Hub
dataset metadata.

The [public dataset
card](https://huggingface.co/datasets/CGIAR-SFP/era-carob) documents
reuse terms for the distributed observations and weather.

Cedric leads transformation/merge review; Namita leads climate
integration and its documentation update. Agree publication
authors/order and affiliations for the shared record, preserving
component-specific credits. Reporting ownership is not authorship. See
[package metadata and credits](audit/packages.json), the [shared
publication metadata](audit/publication.json) and [release/publication
decisions](audit/RELEASE.md). Confirm the shared record’s publication
type and current reporting eligibility with the library/reporting team
before submission. SF-003 can describe an explicitly bounded pre-climate
snapshot, but documentation alone does not complete SF-001 or satisfy
the final climate-inclusive scope.

### ERA data version

The current build uses the **issue \#94 date-only successor of the May
2025 ERA bundle**, labelled `2026-11-23-issue94` and published on 24
November 2026. Its JSON retains the same Majestic Hippo and Industrious
Elephant source cohorts, row order and non-date values, while correcting
date decoding and recovering lost dates. The vocabulary (`2025-05-12`)
and compiled comparison Parquet are unchanged. [Current archive and
SHA-256](audit/inputs.json).

The June replay still uses the original **12 May 2025** bundle through
[historical pins](audit/inputs-historical.json), in a separate cache.
The proposed software version `0.1` is distinct from either input
version.

### Build and inspect the candidate

PRs [\#2](https://github.com/CGIAR-Sustainable-Farming/era-carob/pull/2) and
[\#3](https://github.com/CGIAR-Sustainable-Farming/era-carob/pull/3) are merged.
Start from current main and record its exact commit; for repeatable
review, check out the agreed commit. From a terminal with Git, curl,
Python 3 and R installed:

``` sh
git clone https://github.com/CGIAR-Sustainable-Farming/era-carob.git
cd era-carob
git switch main
git pull --ff-only
git rev-parse HEAD
Rscript -e 'install.packages(c("dplyr","tidyr","stringr","jsonlite","data.table","digest","arrow"), repos="https://cloud.r-project.org")'
export SF001_INPUTS="$PWD/downloaded_data/sf001-issue94"
python3 audit/prepare.py "$SF001_INPUTS"
Rscript audit/build.R
Rscript -e 'd <- as.data.frame(readRDS(file.path(Sys.getenv("SF001_INPUTS"),"sf001-review.rds"))); print(table(d$source)); print(head(d[c("source","source_row","dataset_id","crop_raw","crop","yield")]))'
```

Preparation verifies the two archives and retains the corrected source’s
date audit and holds. The build checks prepared-file hashes and carries
all 900 row/field holds in the local RDS metadata. The build resolves
crops against the supplied ERA vocabulary, checks each retained row
against its source and writes the review dataset locally. For the June
replay, exact snapshot checks and workbook generation, follow the
[reproduction instructions](audit/RELEASE.md#reproduce).

### What the pinned comparison measures

Each retained ERA row has a distinct ordinal in the source archive’s
`Data.Out` outcome table. Each Carob row is one record in the June
agronomy wide table. These units differ. A dataset ID counts a source
study in ERA or a dataset in Carob. A Carob trial is a nonblank
**(dataset_id, trial_id)** pair; study, location or row number cannot
substitute for a trial ID in ERA.

| Pinned candidate | ERA | Carob |
|:---|---:|---:|
| Input rows (ERA source outcomes / Carob wide records) | 110,534 | 246,993 |
| Retained rows | 110,277 | 246,993 |
| Distinct source study / dataset IDs | 1,622 | 201 |
| Identifiable trials | Unknown (no trial IDs) | 41,631 |
| Crop yield rows with numeric kg/ha | 42,283 | 221,165 |

Together these sources contribute **357,270 stacked rows**; this is not
a count of independent observations or trials. Carob trial IDs are
populated on 244,783 rows. Publication-DOI matching gives **21 dataset
links for 14 ERA studies** in the historical comparison; for example,
DK0071 links to three Carob datasets. A shared article flags possible
overlap, not duplicate measurements. Do not subtract 21 rows or discard
all data from these studies. [Study
links](report/audit/publication_links.csv)

| Crop counting rule | ERA only | Both | Carob only |
|:---|---:|---:|---:|
| June replay: distinct nonblank crop strings, trimmed and lowercased | 678 | 54 | 33 |
| June replay: resolved ERA product identities only | 133 | 57 | 6 |
| Corrected pipeline: resolved identities on retained rows | 98 | 52 | 11 |

**678 was a count of labels, not new crops.** The June transform used
`P.Product` before the later crop substitutions. The conservative
comparison uses the bundled ERA master `prod` vocabulary: whole product,
simple product or scientific name must resolve to one plant product. A
small spelling/synonym list aligns labels such as *faba bean / fava
bean*, *sweetpotato / sweet potato* and *lucerne / alfalfa*. Maize
occurs in both; avocado is ERA-only and hazelnut Carob-only among
resolved June products. A product is not necessarily a botanical
species. “Only” means only among resolved observations in these two
inputs.

The [label ledger](report/audit/crop_labels.csv) shows counts and
decisions on both sides. Bamboo–maize is a compound, not another crop;
variety names require parent crop context. Do not assign yield to the
first member of a mixture or conflate rice bean with rice. Ambiguous and
unknown labels stay unresolved. Missing crop accounts for 40,247 ERA and
820 Carob rows in the historical replay. [Current product
list](report/audit/current_products.csv) and [current label
counts](report/audit/current_crop_labels.csv)

### Why the historical totals changed

The [June
report](https://github.com/CGIAR-Sustainable-Farming/era-carob/tree/81eef14c11437bddf8bb5914436e4525b45c6cce)
recorded 244,094 ERA rows and 491,087 stacked rows across 321 columns.
Replay gives **244,041 and 491,034**, respectively, with the same
246,993 Carob baseline, 1,720 ERA IDs and 17 ERA-only country strings.
This run pins R collation to C. Under C.UTF-8 the same inputs produced
243,998 ERA rows (490,991 stacked). Row-order pairing makes counts
sensitive to sort order; the original environment and the remaining
53-row difference are unverified; do not cite either historical total as
new observations. The baseline has 320 fields before the source
indicator.

The old full joins used all common column names as keys and included
unmatched lookup records. Soil joined only on study and site, increasing
182,835 rows to 259,438 before filtering and reshaping. Then the outcome
pivot paired observations by within-variable row number. [Stage-by-stage
keys and counts](report/audit/historical_joins.csv). The corrected build
starts with outcomes, attaches only unambiguous complete lookup keys,
keeps the source ordinal through reshaping and flags unresolved crops.
This sacrifices ambiguous attributes to preserve outcome identity.
Review treatment, replication and unit assumptions before analysis.

### Reusing treatment means

Study AC0017 illustrates what the merged data can support. In Malawi,
maize grain yield averaged 3,990 kg/ha under pit planting plus mulch and
1,840 kg/ha under farmer practice. The **2,150 kg/ha difference** agrees
with the paper’s table across nine seasons. Treat the pair as one
study-period contrast. The reported replication count and arm errors
alone cannot establish its sampling variance. For NN0421, the ERA figure
extraction and the paper’s results text disagree. Review that
discrepancy before pooling the contrast. [Worked examples and primary
sources](report/audit/meta_example.md)

The [crop crosswalk](report/audit/terminag_crop_crosswalk.csv) checks
161 retained crop labels against the [pinned Terminag crop
table](https://github.com/controvoc/terminag/blob/31732136beeb34eda26f1874c2487beecef63cab/values/values_crop.csv).
Of the 67 without an exact name, 4 are listed synonyms, 5 match through
a scientific name, FAO name or spacing, and 9 map through the ERA plant
master by scientific name. Tracing those remaining 49 labels to 2,419
original ERA outcome rows across 92 studies added nine crop matches and
14 broader groups. Eleven labels need Cedric’s source review and 15 have
vocabulary gaps. NN0090 also needs a cultivar check after its crop was
resolved as peach. See [review
decisions](report/audit/crop_source_review.csv) and [study evidence with
source-row locators](report/audit/crop_source_evidence.csv).

Use the [field dictionary](report/field_dictionary.xlsx) or its [CSV
edition](report/field_dictionary.csv) for definitions, units, source
coverage and study-specific exceptions. It compares the merged fields
with [Terminag](https://github.com/controvoc/terminag) and links the
contributing [Carob project](https://github.com/carob-data).

The [schema workbook](report/era_carob_mapping.xlsx) gives field sources
and the number of populated rows. The candidate preserves ERA’s original
outcome, value, unit, uncertainty and harvest-part label beside
harmonised fields. Soil carbon concentration and stock have different
units. An irrigation method can establish irrigation use even when the
water quantity is unknown. ERA’s mean annual site rainfall has its own
field because Carob defines rainfall over the crop season.

### Climate and model readiness

The table below is the **historical May 2025 input screen**, retained
for reproducibility. It uses original ERA outcomes and Carob wide rows,
before any climate join. Coordinate checks require a finite, in-range
pair other than (0,0); dates require a valid day and a plausible
planting year. For ERA we also require a unique recorded season year
matching the planting year. A full season window, grid-cell match and
observed weather are **not** established by this screen.

| test | ERA Data.Out rows | Carob wide rows |
|:---|---:|---:|
| exact planting date | 16,363 | 121,558 |
| nonnegative yield convertible to kg/ha | 42,283 | 221,165 |
| plausible planting date | 0 | 121,536 |
| resolved crop | 95,639 | 240,559 |
| rows | 110,534 | 246,993 |
| screened yield rows outside publication overlap | 0 | 104,542 |
| valid coordinate pair | 105,862 | 242,037 |
| valid location and date | 0 | 120,656 |

The current date-only successor yields **40,655 accepted ERA planting
dates**, from 70,161 raw planting dates on 110,277 retained ERA rows.
The existing same-year screen excludes 29,506 raw dates; 1,237
accepted-date rows lack coordinates. [Current date counts and exact
input pins](report/audit/date_snapshot.json) supersede the historical
date counts above. Eight accepted-date outcomes still have held harvest
dates and fail the climate hold check. These totals do not measure
climate coverage.

The consumer preserves source planting text, requires an exact day
matching a single recorded season year, and rejects year 9999. The
source release retains 900 unresolved row/field findings: no inferred
century, year or missing day, and no automatic filling of held dates.
Climate handoff checks reject held ERA outcome rows. See [date
precision, provenance and
holds](docs/SF-003.md#date-origin-precision-and-source-holds). Climate
has been extracted for 9,096 of 9,097 eligible site-seasons (94,844
observations; an observation needs an exact harvest date as well as a
planting date), and the handoff passes `audit/check_climate.R`. See the
[climate linkage
report](https://cgiar-sustainable-farming.github.io/era-carob/climate/docs/climate_report.html).
The public dataset includes the production handoff as `climate.parquet`.
Namita owns climate integration and source interpretation; Cedric
reviews the transformation.
