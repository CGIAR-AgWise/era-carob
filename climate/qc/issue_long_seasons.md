While preparing the climate linkage, I checked season length (harvest date minus planting date) in the corrected SF-001 candidate (`sf001-review.rds`, built from the issue #94 ERA bundle).

One wheat site-season is far too long to be right:

| dataset_id | Crop | Country | Location | Lat / Lon | Planting | Harvest | Days |
|---|---|---|---|---|---|---|---|
| doi_10.7910_DVN_ZXH0R8 | wheat | Ethiopia | Selka | 6.857 / 40.289 | 2014-08-24 | 2016-01-15 | 509 |

This affects 12 rows, out of 2,398 dated rows in this dataset. A wheat season of 509 days isn't possible, so the harvest year is probably off by one (2015-01-15 would give 144 days, in line with the rest of the dataset, whose median is 153 days).

Could you check these rows against the source dataset and say whether the error is in the Carob data or introduced in the transformation? Until then, the climate linkage will leave these 12 rows out.

(Other seasons over 365 days are all cassava, whose 12–18 month cycle makes them plausible, so they aren't included here.)
