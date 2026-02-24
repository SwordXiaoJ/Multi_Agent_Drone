"""Detection Verifier Service."""

import logging
from typing import List, Dict, Any

from shared.schemas.verification import (
    VerificationReport, VerificationStatus, VerificationTest,
    VerificationTestResult, VerificationRecommendation, VerificationConfig
)

logger = logging.getLogger(__name__)


class Verifier:
    """Verifies drone search results."""

    def __init__(self, config: VerificationConfig = None):
        self.config = config or VerificationConfig()

    async def verify(self, results: List[Dict[str, Any]], request=None) -> VerificationReport:
        """Verify search results."""
        tests = []

        # Test 1: Check if any detections found
        has_detections = False
        for r in results:
            response_text = r.get("response", "")
            if "Detections: 0" not in response_text and "Detections:" in response_text:
                has_detections = True
                break

        tests.append(VerificationTest(
            test_name="detection_found",
            result=VerificationTestResult.PASS if has_detections else VerificationTestResult.FAIL,
            details={"has_detections": has_detections},
        ))

        # Determine overall status
        if has_detections:
            status = VerificationStatus.PASS
            recommendation = VerificationRecommendation.ACCEPT
            notes = "Detections found"
        else:
            status = VerificationStatus.FAIL
            recommendation = VerificationRecommendation.REPLAN_MULTI
            notes = "No detections found"

        return VerificationReport(
            request_id=request.request_id if request else "unknown",
            status=status,
            tests_performed=tests,
            recommendation=recommendation,
            notes=notes,
        )
