import re
from dataclasses import dataclass

from app.models.enums import AIConfidence, EscalationReason


@dataclass(frozen=True)
class EscalationDecision:
    required: bool
    reason: EscalationReason | None


class EscalationService:
    _RULES: tuple[tuple[EscalationReason, re.Pattern[str]], ...] = (
        (
            EscalationReason.SECURITY_SENSITIVE,
            re.compile(
                r"\b(phishing|malware|ransomware|virus|breach|suspicious (?:email|link)|hacked)\b",
                re.IGNORECASE,
            ),
        ),
        (
            EscalationReason.ACCOUNT_SENSITIVE,
            re.compile(
                r"\b(account (?:compromise|takeover)|compromised account|password reset|reset (?:my )?password|mfa reset|2fa reset|authentication reset)\b",
                re.IGNORECASE,
            ),
        ),
        (
            EscalationReason.LOST_OR_STOLEN_EQUIPMENT,
            re.compile(
                r"\b(lost|stolen)\b.{0,40}\b(laptop|phone|device|computer|tablet)\b",
                re.IGNORECASE,
            ),
        ),
        (
            EscalationReason.ADMINISTRATOR_PRIVILEGES,
            re.compile(
                r"\b(admin(?:istrator)? (?:access|rights|privileges)|elevated privileges|sudo)\b",
                re.IGNORECASE,
            ),
        ),
        (
            EscalationReason.SENSITIVE_INFORMATION,
            re.compile(
                r"\b(secret|social security|ssn|credit card|private key|api key|access token)\b",
                re.IGNORECASE,
            ),
        ),
        (
            EscalationReason.HARDWARE_DAMAGE,
            re.compile(
                r"\b(smoke|sparks?|swollen battery|liquid spill|water damage|cracked screen|physical damage)\b",
                re.IGNORECASE,
            ),
        ),
    )

    def decide(
        self,
        *,
        title: str,
        description: str,
        confidence: AIConfidence | None,
        model_recommends: bool,
        attempt_count: int,
        max_attempts: int,
        administrator_escalated: bool,
        provider_failed: bool = False,
        missing_company_knowledge: bool = False,
    ) -> EscalationDecision:
        if administrator_escalated:
            return EscalationDecision(True, EscalationReason.ADMINISTRATOR_DECISION)
        if provider_failed:
            return EscalationDecision(True, EscalationReason.PROVIDER_FAILURE)

        combined = f"{title}\n{description}"
        for reason, pattern in self._RULES:
            if pattern.search(combined):
                return EscalationDecision(True, reason)
        if confidence == AIConfidence.LOW:
            return EscalationDecision(True, EscalationReason.LOW_CONFIDENCE)
        if attempt_count >= max_attempts:
            return EscalationDecision(True, EscalationReason.REPEATED_AI_ATTEMPTS)
        if missing_company_knowledge:
            return EscalationDecision(True, EscalationReason.MISSING_COMPANY_KNOWLEDGE)
        if model_recommends:
            return EscalationDecision(True, EscalationReason.MODEL_RECOMMENDATION)
        return EscalationDecision(False, None)


def get_escalation_service() -> EscalationService:
    return EscalationService()
