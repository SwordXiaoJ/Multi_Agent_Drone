from a2a.types import AgentCapabilities, AgentCard, AgentSkill

try:
    from config.security_config import get_security_config
    _security_config = get_security_config()
    _supports_auth_extended = _security_config.is_secure
except ImportError:
    _supports_auth_extended = False

AGENT_ID = "drone-alpha-search-001"

AGENT_SKILL = AgentSkill(
    id="aerial_search",
    name="Aerial Search - Zone A",
    description="Search zone A (northern sector, open terrain) for objects using aerial drone with camera and YOLO detection",
    tags=["drone", "search", "zone_a", "aerial", "detection", "surveillance", "northern", "vehicle", "tank", "person"],
    examples=[
        "Find a tank in zone A",
        "Search area A for vehicles",
        "Look for personnel in the northern sector",
        "Scan zone A for any objects",
    ]
)

AGENT_CARD = AgentCard(
    name="Drone Alpha - Zone A Search Agent",
    id="drone-alpha-search-001",
    description="Aerial search drone covering Zone A (northern sector). Equipped with camera and YOLO detection.",
    url="http://localhost:9001",
    version="1.0.0",
    defaultInputModes=["text"],
    defaultOutputModes=["text", "application/json"],
    capabilities=AgentCapabilities(streaming=False),
    skills=[AGENT_SKILL],
    supportsAuthenticatedExtendedCard=_supports_auth_extended,
)
