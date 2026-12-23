## 1. Parsing

- [x] 1.1 Credit penalty goals. Verify with synthetic pages that a `(p)` scorer is credited without a warning, two goals by one player count as two, and an unknown suffix still warns: `python -m pytest tests/test_parser.py tests/test_minutes.py`.
- [x] 1.2 Read identifiers from saved-page photos, extending the synthetic fixture to set a photo address. Verify plain, extension and copy-number file names, placeholder and non-numeric names, the original address, and one player across both forms: `python -m pytest tests/test_parser.py tests/test_identity.py tests/test_ingest.py tests/test_web.py`.

## 2. Release

- [x] 2.1 Import the 16 saved tracked-club reports into a throwaway database and compare with the owner's workbook. Verify that Sub-16 J4 goals now agree, identifiers and names correspond one to one, and the only remaining differences are half-time substitutions, Sub-15 J3 duration, the Sub-15 J6 goal and the Sub-15 J9 substitution. Delete the temporary data and commit no real names.
- [x] 2.2 Deploy the admin project to production. Verify the deployment is ready and a signed-out request to the admin URL still requires Vercel sign-in. Uploading the reports stays with the owner.
