"""Source-authored Nao bomb appearance, ownership and failure boundaries."""
import json
from effects_helper_fixtures import run_cases
from effects_visual_motion_fixtures import SETUP, NAO_APPEARANCE_CASES

if __name__ == '__main__':
    result = run_cases(SETUP, NAO_APPEARANCE_CASES)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result['passed'] != result['total']))
