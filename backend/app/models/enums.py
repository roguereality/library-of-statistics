from enum import Enum


class DatasetType(str, Enum):
    research = "research"
    educational = "educational"
    recreational = "recreational"
    community = "community"
    synthetic = "synthetic"


class Visibility(str, Enum):
    public = "public"          # listed and readable by everyone
    unlisted = "unlisted"      # readable by anyone with the link, not listed
    restricted = "restricted"  # owner only (until project memberships exist)


class Subject(str, Enum):
    biology = "biology"
    medicine = "medicine"
    neuroscience = "neuroscience"
    chemistry = "chemistry"
    physics = "physics"
    mathematics = "mathematics"
    economics = "economics"
    psychology = "psychology"
    environmental_science = "environmental_science"
    astronomy = "astronomy"
    sports = "sports"
    entertainment = "entertainment"
    social_sciences = "social_sciences"
    other = "other"


class License(str, Enum):
    cc0 = "CC0-1.0"
    cc_by = "CC-BY-4.0"
    cc_by_sa = "CC-BY-SA-4.0"
    cc_by_nc = "CC-BY-NC-4.0"
    odbl = "ODbL-1.0"
    pddl = "PDDL-1.0"
    other = "Other"
