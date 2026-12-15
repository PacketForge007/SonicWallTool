VERSION = "2.1.0"  # Semantic Versioning: Update this for every new release

APP_NAME = "SonicWallTool"

GITHUB_RELEASE_API = (
    "https://api.github.com/repos/PacketForge007/SonicWallTool/releases/latest"
)

DEFAULT_PASSWORD = "Admin@12345"

# User template
USER_TEMPLATE_COLUMNS = ["Username", "Password", "Group", "TOTP"]
USER_TEMPLATE_DATA = [
    ["User1", "Admin@1234", "", "Yes"],
    ["User2", "Admin@1234", "Group1", "No"],
    ["User3", "Admin@1234", "Group1, Group2", "Yes"],
]

# Address Object template
ADDRESS_TEMPLATE_COLUMNS = ["Name", "Address", "Zone", "Group"]
ADDRESS_TEMPLATE_DATA = [
    ["Abc", "172.16.1.0/24", "LAN", "Group1"],
    ["Def", "192.168.10.1", "LAN", "Group1, Group2"],
    ["Ghi", "100.100.100.100", "WAN", "Telnet Grp"],
    ["Jkl_FQDN", "google.com", "WAN", "FQDN_Grp1"],
    ["Mno", "*.facebook.com", "WAN", "FQDN_Grp2"],
    ["Pqr", "00:11:22:aa:bb:cc", "LAN", "Group2"],
    ["Stu", "10.10.1.1-10.10.1.10", "LAN", ""],
]

# Service Object template
SERVICE_TEMPLATE_COLUMNS = ["Name", "Protocol", "Port", "Group"]
SERVICE_TEMPLATE_DATA = [
    ["Abc", "tcp", 22, "SSH_Grp"],
    ["Def", "udp", 22, "SSH_Grp, SSH_Grp2"],
    ["Ghi", "tcp", 23, "Telnet_Grp"],
    ["Yz", "tcp", "25-26", ""],
]

# Group template
GROUP_TEMPLATE_COLUMNS = ["Group", "Member", "TOTP"]
GROUP_TEMPLATE_DATA = [
    ["Group1", "", "Yes"],
    ["Group2", "User1", "No"],
    ["Group3", "User2, User3", "Yes"],
]

# DHCP template
DHCP_TEMPLATE_COLUMNS = ["Name", "MAC", "IP", "Mask", "GW", "DNS"]
DHCP_TEMPLATE_DATA = [
    ["PC-01", "00:11:22:33:44:55", "192.168.1.10", "255.255.255.0", "192.168.1.1", "8.8.8.8"],
    ["PC-02", "AA:BB:CC:DD:EE:FF", "192.168.1.11", "255.255.255.0", "192.168.1.1", "8.8.8.8, 8.8.4.4"],
]