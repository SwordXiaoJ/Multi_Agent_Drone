from a2a.types import AgentCapabilities, AgentCard, AgentSkill

try:
    from config.security_config import get_security_config
    _security_config = get_security_config()
    _supports_auth_extended = _security_config.is_secure
except ImportError:
    _supports_auth_extended = False

AGENT_ID = "drone-bravo-search-001"

AGENT_SKILL = AgentSkill(
    id="aerial_search",
    name="Aerial Search - Zone B",
    description="Search zone B (central sector, mixed terrain) for objects using aerial drone with camera and YOLO detection",
    tags=["drone", "search", "zone_b", "aerial", "detection", "surveillance", "central", "vehicle", "tank", "person"],
    examples=[
        "Find a tank in zone B",
        "Search area B for vehicles",
        "Look for personnel in the central sector",
        "Scan zone B for any objects",
    ]
)

AGENT_CARD = AgentCard(
    name="Drone Bravo - Zone B Search Agent",
    id="drone-bravo-search-001",
    description="Aerial search drone covering Zone B (central sector). Equipped with camera and YOLO detection.",
    url="http://localhost:9002",
    version="1.0.0",
    defaultInputModes=["text"],
    defaultOutputModes=["text", "application/json"],
    capabilities=AgentCapabilities(streaming=False),
    skills=[AGENT_SKILL],
    supportsAuthenticatedExtendedCard=_supports_auth_extended,
)
