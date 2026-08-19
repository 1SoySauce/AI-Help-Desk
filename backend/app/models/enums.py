from enum import Enum


class UserRole(str, Enum):
    EMPLOYEE = "employee"
    ADMINISTRATOR = "administrator"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TicketCategory(str, Enum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCOUNT_ACCESS = "account_access"
    SECURITY = "security"
    OTHER = "other"


class AIConfidence(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AIGenerationStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"


class AIFailureCategory(str, Enum):
    AUTHENTICATION = "authentication"
    PERMISSION = "permission"
    RATE_LIMIT = "rate_limit"
    QUOTA = "quota"
    MODEL_ACCESS = "model_access"
    PROVIDER_HTTP = "provider_http"
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    REFUSAL = "refusal"
    INCOMPLETE = "incomplete"
    INVALID_RESPONSE = "invalid_response"
    PERSISTENCE = "persistence"
    CONFIGURATION = "configuration"


class EscalationReason(str, Enum):
    ADMINISTRATOR_DECISION = "administrator_decision"
    SECURITY_SENSITIVE = "security_sensitive"
    ACCOUNT_SENSITIVE = "account_sensitive"
    LOST_OR_STOLEN_EQUIPMENT = "lost_or_stolen_equipment"
    ADMINISTRATOR_PRIVILEGES = "administrator_privileges"
    SENSITIVE_INFORMATION = "sensitive_information"
    HARDWARE_DAMAGE = "hardware_damage"
    LOW_CONFIDENCE = "low_confidence"
    PROVIDER_FAILURE = "provider_failure"
    REPEATED_AI_ATTEMPTS = "repeated_ai_attempts"
    MODEL_RECOMMENDATION = "model_recommendation"
    MISSING_COMPANY_KNOWLEDGE = "missing_company_knowledge"


class AIReviewRating(str, Enum):
    HELPFUL = "helpful"
    PARTIALLY_HELPFUL = "partially_helpful"
    NOT_HELPFUL = "not_helpful"
    UNSAFE = "unsafe"
