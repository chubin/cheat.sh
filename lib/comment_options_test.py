"""
Regression tests for the ``?c`` / ``?C`` query options (issue #348).

``?c`` / ``?C`` set ``add_comments=False`` (and ``unindent_code=True`` for
``C``), which makes ``frontend.ansi`` render question answers through
``fmt.comments.code_blocks()``.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fmt.comments
import frontend.ansi

TEXT = """Use list() to build a list:

    >>> list((1, 2, 3))
    [1, 2, 3]
"""


def _question_answer():
    return {
        "topic": "python/list",
        "topic_type": "question",
        "answer": TEXT,
        "format": "code",
        "filetype": "python",
    }


def _visualize(request_options):
    data = {
        "query": "python/list",
        "keyword": None,
        "answers": [_question_answer()],
    }
    return frontend.ansi.visualize(data, request_options)


def test_code_blocks_does_not_crash():
    blocks = fmt.comments.code_blocks(TEXT, wrap_lines=True)
    assert blocks
    assert any(block[0] == 1 for block in blocks)
    assert fmt.comments.code_blocks(TEXT.encode("utf-8"), wrap_lines=True) == blocks


def test_c_option_renders_question_answer():
    result, found = _visualize({"add_comments": False, "unindent_code": False})
    assert found
    assert "list" in result


def test_C_option_shifts_code():
    result_c, _ = _visualize({"add_comments": False, "unindent_code": False})
    result_C, _ = _visualize({"add_comments": False, "unindent_code": True})
    assert result_C != result_c
