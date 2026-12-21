export const SUBJECTS = [
  "biology", "medicine", "neuroscience", "chemistry", "physics", "mathematics", "economics",
  "psychology", "environmental_science", "astronomy", "sports", "entertainment", "social_sciences", "other",
] as const;

export const DATASET_TYPES = ["research", "educational", "recreational", "community", "synthetic"] as const;
export const VISIBILITIES = [
  { value: "public", label: "Public: listed for everyone" },
  { value: "unlisted", label: "Unlisted: only people with the link" },
  { value: "restricted", label: "Restricted: only me" },
] as const;

export const LICENSES = [
  { value: "CC0-1.0", label: "CC0 (public domain)" },
  { value: "CC-BY-4.0", label: "CC BY 4.0 (credit the author)" },
  { value: "CC-BY-SA-4.0", label: "CC BY-SA 4.0 (credit, share alike)" },
  { value: "CC-BY-NC-4.0", label: "CC BY-NC 4.0 (non-commercial)" },
  { value: "ODbL-1.0", label: "ODbL 1.0 (open database)" },
  { value: "PDDL-1.0", label: "PDDL 1.0 (public domain dedication)" },
  { value: "Other", label: "Other (explain in the description)" },
] as const;

export const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "title", label: "Title A to Z" },
  { value: "rows", label: "Most rows" },
] as const;
