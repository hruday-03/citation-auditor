from datetime import date

import pytest

from citation_auditor.arxiv import Paper
from citation_auditor.judge import judge

PAPER = Paper(
    arxiv_id="1", title="A Paper", authors=["A B"], abstract="We train models on 8 GPUs.",
    published=date(2020, 1, 1), url="https://arxiv.org/abs/1",
)


def test_prompt_contains_claim_and_abstract(fake_llm):
    llm = fake_llm(reply={"label": "SUPPORTS", "quote": "q", "reason": "r"})
    judge("Models were trained on GPUs", PAPER, llm)
    assert "Models were trained on GPUs" in llm.prompts[0]
    assert "We train models on 8 GPUs." in llm.prompts[0]


@pytest.mark.parametrize("label", ["SUPPORTS", "MISREPRESENTS", "UNVERIFIABLE"])
def test_each_label_parses(fake_llm, label):
    out = judge("c", PAPER, fake_llm(reply={"label": label, "quote": "q", "reason": "r"}))
    assert (out.label, out.quote, out.reason) == (label, "q", "r")


@pytest.mark.parametrize(
    "reply, error",
    [
        ({"label": "METADATA_ERROR", "quote": "", "reason": ""}, None),  # label the LLM may not use
        ({"nonsense": 1}, None),
        (None, ValueError("bad json")),
    ],
)
def test_unusable_answers_become_unverifiable(fake_llm, reply, error):
    out = judge("c", PAPER, fake_llm(reply=reply, error=error))
    assert out.label == "UNVERIFIABLE"
