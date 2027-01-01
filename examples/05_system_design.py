"""Use the estimator and walk through a case study from the command line.

Run:  python examples/05_system_design.py
"""

from learning_hub.sysdesign import cases
from learning_hub.sysdesign.estimator import EstimateInput, estimate

# Size a chat product: 50 M daily users, 40 messages sent and 200 read each.
sizing = estimate(
    EstimateInput(
        daily_active_users=50_000_000,
        writes_per_user_per_day=40,
        reads_per_user_per_day=200,
        avg_object_bytes=300,
        avg_response_bytes=600,
        retention_years=3,
    )
)
print("Chat system, back of the envelope")
for line in sizing["summary"]:
    print(f"  {line['label']:42} {line['value']}")

case = cases.get_case("chat-system")
print(f"\n{case['title']}: {case['prompt']}\n")
for phase in cases.FRAMEWORK:
    print(f"{phase['title']} ({phase['minutes']} min) - {phase['prompt']}")
print("\nHigh-level design:")
for step in case["high_level"]:
    print(f"  - {step}")
print(case["diagram"])

covered = [0, 1, 2, 4]
score = cases.score_mock("chat-system", covered)
print(f"\nSelf-score after a mock interview: {score['score']}/{score['total']} ({score['verdict']})")
for item in score["missed"]:
    print(f"  missed: {item}")
