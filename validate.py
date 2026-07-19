import json
import os


def run_validation():
    print("--- Stage 6: Validation & Accuracy Report ---\n")

    # 1. Ensure our files exist
    if not os.path.exists("data/results_cache.json"):
        print("Error: No cache found. Run main.py first to generate AI predictions.")
        return

    with open("data/ground_truth.json", "r", encoding="utf-8") as f:
        ground_truth = json.load(f)

    with open("data/results_cache.json", "r", encoding="utf-8") as f:
        cache = json.load(f)

    total_cases = len(ground_truth)
    if total_cases == 0:
        print("No test cases found in ground_truth.json.")
        return

    intent_matches = 0
    field_matches = 0

    # 2. Compare every test case
    for test in ground_truth:
        raw_text = test["raw_text"]

        if raw_text not in cache:
            print(f"[X] SKIP: '{raw_text[:30]}...' not found in cache. Run main.py to process it.")
            continue

        actual = cache[raw_text]

        # Check Intent Accuracy
        intent_ok = actual.get("intent") == test.get("intent")
        if intent_ok:
            intent_matches += 1

        # Check Field Accuracy (Date, Time, Service)
        fields_ok = (
                actual.get("date") == test.get("date") and
                actual.get("time") == test.get("time") and
                actual.get("service") == test.get("service")
        )
        if fields_ok:
            field_matches += 1

        # 3. Print a Failure Report for debugging
        if not intent_ok or not fields_ok:
            print(f"[FAIL] Input: {raw_text}")
            if not intent_ok:
                print(f"       -> Intent: Expected '{test.get('intent')}', Got '{actual.get('intent')}'")
            if not fields_ok:
                print(
                    f"       -> Fields: Expected (Date: {test.get('date')}, Time: {test.get('time')}, Service: {test.get('service')})")
                print(
                    f"                  Got      (Date: {actual.get('date')}, Time: {actual.get('time')}, Service: {actual.get('service')})")
            print("-" * 50)

    # 4. Calculate final grades
    print("\n=== FINAL ACCURACY SCORES ===")
    print(f"Intent Accuracy: {(intent_matches / total_cases) * 100:.1f}%")
    print(f"Field Accuracy:  {(field_matches / total_cases) * 100:.1f}%")

    if intent_matches == total_cases and field_matches == total_cases:
        print("\n🎉 PERFECT SCORE! Your prompt is locked in and ready for production.")
    else:
        print("\n🛠 NEXT STEP: Review the [FAIL] reports above to fix your ground_truth.json or refine your AI prompt.")


if __name__ == "__main__":
    run_validation()