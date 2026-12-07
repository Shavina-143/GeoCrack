# BimSanna - Gemini evaluation

## Warning signs in one photo (12 photos)

| Measure | Result |
|---|---|
| Photos WITH a sign where Gemini found one (sensitivity) | 7/7 (100%) |
| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | 2/5 (40%) |
| Photos with NO sign where Gemini mentioned any sign, even low | 5/5 (100%) |
| Right sign type named (photos labelled with a type) | - |
| 'Photo usable?' agreed with the person | 12/12 (100%) |

Average time per Gemini call: 68.6 s

Gemini only describes what it sees. The level (green/amber/red) is set by fixed rules (tests/test_rules.py), so these numbers measure the AI part only.

## Skipped
- ok_03: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- ok_06: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- ok_08: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- crack_pair_01: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
