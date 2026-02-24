from a2a.types import AgentCapabilities, AgentCard, AgentSkill

try:
    from config.security_config import get_security_config
    _security_config = get_security_config()
    _supports_auth_extended = _security_config.is_secure
except ImportError:
    _supports_auth_extended = False

AGENT_ID = "drone-charlie-search-001"

AGENT_SKILL = AgentSkill(
    id="aerial_search",
    name="Aerial Search - Zone C",
    description="Search zone C (southern sector, forested area) for objects using aerial drone with camera and YOLO detection",
    tags=["drone", "search", "zone_c", "aerial", "detection", "surveillance", "southern", "vehicle", "tank", "person"],
    examples=[
        "Find a tank in zone C",
        "Search area C for vehicles",
        "Look for personnel in the southern sector",
        "Scan zone C for any objects",
    ]
)

AGENT_CARD = AgentCard(
    name="Drone Charlie - Zone C Search Agent",
    id="drone-charlie-search-001",
    description="Aerial search drone covering Zone C (southern sector). Equipped with camera and YOLO detection.",
    url="http://localhost:9003",
    version="1.0.0",
    defaultInputModes=["text"],
    defaultOutputModes=["text", "application/json"],
    capabilities=AgentCapabilities(streaming=False),
    skills=[AGENT_SKILL],
    supportsAuthenticatedExtendedCard=_supports_auth_extended,
)
