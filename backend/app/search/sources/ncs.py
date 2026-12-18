"""NCS 파일 조회: 직무(세분류 코드) → 능력단위 이름
- DB에 능력단위 표가 없어서 input/ncs_*.csv 파일에서 바로 읽음
"""
import logging
from functools import cached_property

logger = logging.getLogger(__name__)


class NcsLookup:
    @cached_property
    def duty_units(self) -> dict[str, list[str]]:
        """직무 코드 → 능력단위 이름 (NCS 파일에서 바로 읽음, DB에 능력단위 표가 없어서)"""
        try:
            from app.batch.base_data import load_duty_units
            return load_duty_units()
        except Exception as e:
            logger.warning("    [검색] NCS 능력단위 파일을 못 읽음 → 지식그래프만 사용 (%s)", e)
            return {}
