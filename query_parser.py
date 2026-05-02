"""
query_parser.py
───────────────
Extracts structured intent from a raw search query.
Identifies vendor, software name, and version so the
rest of the pipeline can do contextual verification.
"""

import re
from dataclasses import dataclass, field

# Known vendors → their canonical domains + trusted partner domains
# Organised by category for maintainability.
# To add a vendor: drop one entry in the right category.
VENDOR_REGISTRY: dict[str, dict] = {

    # ── Industrial / Engineering software ───────────────────────────────
    "siemens": {
        "canonical": ["siemens.com"],
        "trusted":   [
            "siemens-info.com",
            "sieportal.siemens.com",
            "support.industry.siemens.com",
            "industry-mobile-support.siemens-info.com",
            "ad.siemens.com.cn",
        ],
    },
    "rockwell": {
        "canonical": ["rockwellautomation.com"],
        "trusted":   ["literature.rockwellautomation.com"],
    },
    "schneider": {
        "canonical": ["se.com", "schneider-electric.com"],
        "trusted":   ["ecostruxureit.com"],
    },
    "honeywell": {
        "canonical": ["honeywell.com"],
        "trusted":   ["process.honeywell.com"],
    },
    "beckhoff": {
        "canonical": ["beckhoff.com"],
        "trusted":   ["infosys.beckhoff.com"],
    },
    "omron": {
        "canonical": ["omron.com", "ia.omron.com"],
        "trusted":   [],
    },
    "abb": {
        "canonical": ["abb.com"],
        "trusted":   ["library.e.abb.com"],
    },

    # ── CAD / CAE / Simulation ────────────────────────────────────────────
    "autodesk": {
        "canonical": ["autodesk.com"],
        "trusted":   [
            "knowledge.autodesk.com",
            "apps.autodesk.com",
            "manage.autodesk.com",
        ],
    },
    "ansys": {
        "canonical": ["ansys.com"],
        "trusted":   ["customer.ansys.com", "forum.ansys.com"],
    },
    "ptc": {
        "canonical": ["ptc.com"],
        "trusted":   ["support.ptc.com", "university.ptc.com"],
    },
    "dassault": {
        "canonical": ["3ds.com", "dassaultsystemes.com"],
        "trusted":   ["help.3ds.com", "r1132.3ds.com"],
    },
    "solidworks": {
        "canonical": ["solidworks.com"],
        "trusted":   ["help.solidworks.com", "forum.solidworks.com"],
    },
    "altair": {
        "canonical": ["altair.com"],
        "trusted":   [],
    },
    "hexagon": {
        "canonical": ["hexagon.com", "hexagonmi.com"],
        "trusted":   [],
    },

    # ── Developer tools / IDEs / Platforms ───────────────────────────────
    "microsoft": {
        "canonical": ["microsoft.com", "visualstudio.com", "azure.com"],
        "trusted":   [
            "github.com",
            "aka.ms",
            "learn.microsoft.com",
            "devblogs.microsoft.com",
            "nuget.org",
        ],
    },
    "jetbrains": {
        "canonical": ["jetbrains.com"],
        "trusted":   ["plugins.jetbrains.com"],
    },
    "hashicorp": {
        "canonical": ["hashicorp.com", "terraform.io"],
        "trusted":   ["registry.terraform.io", "developer.hashicorp.com"],
    },
    "docker": {
        "canonical": ["docker.com"],
        "trusted":   ["hub.docker.com", "docs.docker.com"],
    },
    "atlassian": {
        "canonical": ["atlassian.com"],
        "trusted":   [
            "confluence.atlassian.com",
            "jira.atlassian.com",
            "marketplace.atlassian.com",
        ],
    },
    "github": {
        "canonical": ["github.com", "githubusercontent.com"],
        "trusted":   ["docs.github.com", "cli.github.com"],
    },
    "gitlab": {
        "canonical": ["gitlab.com"],
        "trusted":   ["docs.gitlab.com"],
    },

    # ── Creative / Media software ─────────────────────────────────────────
    "adobe": {
        "canonical": ["adobe.com"],
        "trusted":   [
            "helpx.adobe.com",
            "creativecloud.adobe.com",
            "adobeexchange.com",
        ],
    },
    "affinity": {
        "canonical": ["affinity.serif.com"],
        "trusted":   ["forum.affinity.serif.com"],
    },
    "blackmagic": {
        "canonical": ["blackmagicdesign.com"],
        "trusted":   [],
    },
    "foundry": {
        "canonical": ["foundry.com"],
        "trusted":   ["learn.foundry.com"],
    },
    "maxon": {
        "canonical": ["maxon.net"],
        "trusted":   [],
    },
    "blender": {
        "canonical": ["blender.org"],
        "trusted":   ["developer.blender.org", "extensions.blender.org"],
    },

    # ── Scientific / Data / ML tools ─────────────────────────────────────
    "mathworks": {
        "canonical": ["mathworks.com"],
        "trusted":   ["uk.mathworks.com", "de.mathworks.com"],
    },
    "ni": {
        "canonical": ["ni.com", "nationalinstruments.com"],
        "trusted":   [],
    },
    "wolfram": {
        "canonical": ["wolfram.com", "wolfram.com"],
        "trusted":   ["reference.wolfram.com", "library.wolfram.com"],
    },
    "esri": {
        "canonical": ["esri.com"],
        "trusted":   ["pro.arcgis.com", "developers.arcgis.com"],
    },
    "anaconda": {
        "canonical": ["anaconda.com"],
        "trusted":   ["docs.anaconda.com", "repo.anaconda.com"],
    },

    # ── Networking / Security tools ───────────────────────────────────────
    "cisco": {
        "canonical": ["cisco.com"],
        "trusted":   [
            "software.cisco.com",
            "developer.cisco.com",
            "learningnetwork.cisco.com",
        ],
    },
    "paloalto": {
        "canonical": ["paloaltonetworks.com"],
        "trusted":   ["docs.paloaltonetworks.com", "live.paloaltonetworks.com"],
    },
    "fortinet": {
        "canonical": ["fortinet.com"],
        "trusted":   ["docs.fortinet.com"],
    },
    "wireshark": {
        "canonical": ["wireshark.org"],
        "trusted":   [],
    },
    "nmap": {
        "canonical": ["nmap.org"],
        "trusted":   [],
    },
    "putty": {
        "canonical": ["putty.org", "chiark.greenend.org.uk"],
        "trusted":   [],
    },

    # ── Remote access / Collaboration ────────────────────────────────────
    "anydesk": {
        "canonical": ["anydesk.com"],
        "trusted":   [],
    },
    "teamviewer": {
        "canonical": ["teamviewer.com"],
        "trusted":   ["community.teamviewer.com"],
    },
    "zoom": {
        "canonical": ["zoom.us"],
        "trusted":   ["support.zoom.us", "marketplace.zoom.us"],
    },
    "slack": {
        "canonical": ["slack.com"],
        "trusted":   ["api.slack.com", "app.slack.com"],
    },

    # ── Operating systems / Virtualisation ───────────────────────────────
    "vmware": {
        "canonical": ["vmware.com", "broadcom.com"],
        "trusted":   ["docs.vmware.com", "customerconnect.vmware.com"],
    },
    "virtualbox": {
        "canonical": ["virtualbox.org"],
        "trusted":   [],
    },
    "ubuntu": {
        "canonical": ["ubuntu.com"],
        "trusted":   ["launchpad.net", "discourse.ubuntu.com"],
    },
    "canonical": {
        "canonical": ["canonical.com"],
        "trusted":   ["ubuntu.com"],
    },
    "redhat": {
        "canonical": ["redhat.com"],
        "trusted":   ["access.redhat.com", "catalog.redhat.com"],
    },

    # ── Cloud platforms ───────────────────────────────────────────────────
    "aws": {
        "canonical": ["aws.amazon.com", "amazonaws.com"],
        "trusted":   ["docs.aws.amazon.com", "console.aws.amazon.com"],
    },
    "google": {
        "canonical": ["google.com", "googleapis.com"],
        "trusted":   [
            "cloud.google.com",
            "developers.google.com",
            "console.cloud.google.com",
        ],
    },
    "apple": {
        "canonical": ["apple.com"],
        "trusted":   ["developer.apple.com", "support.apple.com"],
    },

    # ── Databases ─────────────────────────────────────────────────────────
    "oracle": {
        "canonical": ["oracle.com"],
        "trusted":   ["docs.oracle.com", "apex.oracle.com"],
    },
    "mysql": {
        "canonical": ["mysql.com"],
        "trusted":   ["dev.mysql.com"],
    },
    "postgresql": {
        "canonical": ["postgresql.org"],
        "trusted":   [],
    },
    "mongodb": {
        "canonical": ["mongodb.com"],
        "trusted":   ["www.mongodb.com", "docs.mongodb.com"],
    },
    "elastic": {
        "canonical": ["elastic.co"],
        "trusted":   ["discuss.elastic.co"],
    },
}

# Product name → vendor key aliases
# Handles cases where user searches by product name, not vendor name
PRODUCT_ALIASES: dict[str, str] = {
    # Autodesk products
    "autocad":      "autodesk",
    "revit":        "autodesk",
    "inventor":     "autodesk",
    "fusion":       "autodesk",
    "maya":         "autodesk",
    "3dsmax":       "autodesk",
    "navisworks":   "autodesk",
    # Adobe products
    "photoshop":    "adobe",
    "illustrator":  "adobe",
    "premiere":     "adobe",
    "acrobat":      "adobe",
    "lightroom":    "adobe",
    "indesign":     "adobe",
    "aftereffects": "adobe",
    # Microsoft products
    "windows":      "microsoft",
    "office":       "microsoft",
    "excel":        "microsoft",
    "word":         "microsoft",
    "teams":        "microsoft",
    "vscode":       "microsoft",
    "powershell":   "microsoft",
    "dotnet":       "microsoft",
    # Siemens products
    "tia":          "siemens",
    "step7":        "siemens",
    "wincc":        "siemens",
    "nx":           "siemens",
    "solid":        "siemens",   # Solid Edge
    # MathWorks products
    "matlab":       "mathworks",
    "simulink":     "mathworks",
    # Cisco products
    "packettracer": "cisco",
    "gns3":         "cisco",     # commonly used alongside Cisco
    # Docker
    "kubernetes":   "docker",    # broad association; adjust if needed
    # Rockwell products
    "studio5000":   "rockwell",
    "rslogix":      "rockwell",
    "factorytalk":  "rockwell",
    # PTC products
    "creo":         "ptc",
    "windchill":    "ptc",
    "thingworx":    "ptc",
    # ANSYS products
    "fluent":       "ansys",
    "mechanical":   "ansys",
    "workbench":    "ansys",
    # Dassault products
    "catia":        "dassault",
    "solidworks":   "solidworks",
    "enovia":       "dassault",
    # JetBrains products
    "pycharm":      "jetbrains",
    "intellij":     "jetbrains",
    "clion":        "jetbrains",
    "webstorm":     "jetbrains",
    "rider":        "jetbrains",
}
_STOPWORDS = {
    "official", "download", "free", "full", "version", "latest",
    "install", "setup", "get", "how", "to", "the", "a", "an",
    "and", "or", "for", "of", "trial", "crack", "keygen",
}


@dataclass
class ParsedQuery:
    raw: str
    vendor: str | None          = None   # e.g. "siemens"
    vendor_info: dict           = field(default_factory=dict)
    software: str | None        = None   # e.g. "TIA Portal"
    version: str | None         = None   # e.g. "V17"
    meaningful_tokens: list[str]= field(default_factory=list)


def parse_query(raw: str) -> ParsedQuery:
    pq = ParsedQuery(raw=raw)
    lower = raw.lower()

    # ── Detect vendor ────────────────────────────────────────────────────
    # First pass: direct vendor name match
    for vendor_key in VENDOR_REGISTRY:
        if re.search(rf"\b{re.escape(vendor_key)}\b", lower):
            pq.vendor = vendor_key
            pq.vendor_info = VENDOR_REGISTRY[vendor_key]
            break

    # Second pass: product alias match (e.g. "autocad" → "autodesk")
    if not pq.vendor:
        tokens_raw = re.findall(r"[a-z0-9]+", lower)
        for token in tokens_raw:
            if token in PRODUCT_ALIASES:
                vendor_key = PRODUCT_ALIASES[token]
                if vendor_key in VENDOR_REGISTRY:
                    pq.vendor = vendor_key
                    pq.vendor_info = VENDOR_REGISTRY[vendor_key]
                    break

    # ── Detect version  (V17, v17, 2024, R2023b, etc.) ───────────────────
    version_match = re.search(
        r"\b(v\d[\d.]*|r\d{4}[a-z]?|\d{4}[a-z]?|\d+\.\d+[\d.]*)\b",
        lower,
    )
    if version_match:
        pq.version = version_match.group(1).upper()

    # ── Meaningful tokens (for relevance scoring) ────────────────────────
    tokens = re.findall(r"[a-z0-9]+", lower)
    pq.meaningful_tokens = [
        t for t in tokens
        if len(t) > 2 and t not in _STOPWORDS
    ]

    # ── Rough software name extraction ───────────────────────────────────
    # Strip vendor + version + stopwords, capitalise remaining words
    noise = {pq.vendor or "", pq.version.lower() if pq.version else ""}
    software_tokens = [
        t for t in pq.meaningful_tokens
        if t not in noise
    ]
    if software_tokens:
        pq.software = " ".join(software_tokens).title()

    return pq