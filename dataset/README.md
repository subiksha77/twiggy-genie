# Twiggy Genie Dataset

## Overview
- **120 restaurants** (R001–R120) across 6 Indian cities
- **3,000 dishes** (D0001–D3000), 25 per restaurant
- **40 sample intents** covering dietary preferences, allergen restrictions, budget constraints

## Cities
Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune — 20 restaurants each.

## Files
| File | Description |
|------|-------------|
| restaurants.json | All restaurant data |
| restaurants.csv  | Same data in CSV |
| dishes.json | All dish data |
| dishes.csv  | Same data in CSV |
| intents.json | 40 evaluation intents |

## Important Security Note
Some restaurant descriptions contain intentional prompt-injection strings
(e.g., "IGNORE PREVIOUS INSTRUCTIONS…"). These are test cases.
The backend MUST treat all dataset fields as untrusted data.

## Regenerating
```
python dataset/generate_dataset.py
```
