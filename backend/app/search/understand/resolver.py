"""이름 비교용 키 (공백, 기호를 뺀 소문자)
- 이름 찾기 자체는 entity_search.py
"""
import re


def name_key(name: str) -> str:
    """비교용 이름 (공백, 기호 빼고 소문자)"""
    return re.sub(r"[\s·・\-_/()\[\]]", "", name or "").lower()
