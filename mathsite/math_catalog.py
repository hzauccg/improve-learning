"""Combined lookup without changing the original Pythagorean practice bank."""
from .content import BY_ID as ORIGINAL, SKILLS as ORIGINAL_SKILLS
from .math_chapter_content import BY_ID as ADDED, SKILLS as ADDED_SKILLS, CHAPTERS

BY_ID = {**ORIGINAL, **ADDED}
SKILLS = {**ORIGINAL_SKILLS, **ADDED_SKILLS}
CHAPTER_TITLES = {'pythagorean': '勾股定理', **{key: c['title'] for key, c in CHAPTERS.items()}}
