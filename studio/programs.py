"""The programs Studio offers to start from. Links such as /#program=escrow use these ids."""
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "examples/programs"
# id, title, what it does, and a line that a rule depends on ("" when the proof is too long for Studio).
# swap_pool.crust is not here: its proof takes most of the time Studio allows.
PROGRAMS = (
    ("agent_budget", "Agent spending limit", "An AI agent can never spend past the limit its owner set.",
     "    require amount <= budget.limit - budget.spent;\n"),
    ("escrow", "SOL escrow", "A buyer's SOL goes to the seller or back to the buyer. Nobody else can move it.",
     "    require deal.available >= amount;\n"),
    ("token_escrow", "Token escrow", "The same for USDC and other SPL tokens, held in a vault only the program opens.",
     "    require buyer == deal.buyer && seller == deal.seller;\n"),
    ("key_vault", "Post-quantum key record", "Rotate a wallet's key set. No epoch can be used twice.",
     "    require epoch == vault.epoch;\n"),
    ("piggy_bank", "Piggy bank (beginner)", "Add coins, but never past the cap you chose. The simplest program to start with.",
     "    require piggy.saved + amount <= piggy.cap;\n"),
    ("launch_curve", "Token launchpad", "A bonding curve with no owner and no withdraw. Its proof takes about a minute, so prove it on your machine.", ""),
    ("attendance", "Attendance", "Research starter: Each person checks in once per session, and never more than the seats", ""),
    ("classroom_poll", "Classroom poll", "Research starter: One wallet, one ballot, and the three sums are always all ballots. Not for elections", ""),
    ("counter", "Counter", "Research starter: Counts up. Only its owner can, and a reset is counted too", ""),
    ("document_versions", "Document versions", "Research starter: The newest hash of a text. Nobody overwrites a version they did not see", ""),
    ("evidence_status", "Evidence status", "Research starter: Recorded, repeated or withdrawn. The author can never be the reviewer", ""),
    ("lab_quota", "Lab quota", "Research starter: Minutes on a shared machine, never more than the cap in one window", ""),
    ("library_loan", "Library loan", "Research starter: One thing that is with one person or with nobody", ""),
    ("price_quote", "Price quote", "Research starter: Amount times price, rounded down and up. No orders, no market", ""),
    ("score_card", "Score card", "Research starter: Count, sum, best, worst and mean of some marks. Fictional", ""),
    ("tournament", "Tournament", "Research starter: A knockout for four. Only winners get to the last match", ""),
    ("two_person_rule", "Two-person rule", "Research starter: Nothing is agreed until a second person says yes to the same text", ""),
    ("unit_converter", "Unit converter", "Research starter: Changes the decimals of an amount, and keeps what does not fit", ""),
)


def programs() -> list[dict]:
    return [{"id": name, "title": title, "summary": summary, "breaks": line,
             "source": (FOLDER / f"{name}.crust").read_text(encoding="utf-8")}
            for name, title, summary, line in PROGRAMS]
