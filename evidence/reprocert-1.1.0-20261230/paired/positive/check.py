"""Summarize a supplied public observer job extract without running its workload."""
import json
import os
from pathlib import Path

job = json.loads(Path("job.json").read_text(encoding="utf-8"))
required = {
    "duplicate_keeps_original_after_close_and_named_descriptor_reuse",
    "successful_link_preserves_zero_link_snapshot_and_reports_transition",
    "failed_link_keeps_destination_and_does_not_report_a_transition",
    "successful_anonymous_open_retains_the_write_but_cannot_authorize_a_surface",
    "failed_anonymous_attempt_retains_intent_without_a_success_warning",
    "directory_flag_alone_does_not_imply_an_anonymous_file",
    "named_create_stays_complete_even_when_its_name_looks_anonymous",
    "two_live_anonymous_opens_match_independent_fstat_and_remain_incomplete",
    "dropped_open_cannot_borrow_the_last_retained_sequence",
    "failed_open_and_directory_open_produce_no_success_samples",
}
seen = {name for name in required if "test " + name + " ... ok" in job["lines"]}
report = dict(matches=len(seen), missing=sorted(required - seen))
target = Path(os.environ["REPROCERT_OUTPUT_DIR"]) / "observations.json"
target.write_text(json.dumps(report, sort_keys=True) + "\n", encoding="utf-8")
