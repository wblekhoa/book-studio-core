"""Generic reader profiles for the apply_profile edit (BSC-EDIT-PROFILE-001): reflow rules only, no book selectors.

Kept as Python text so the public tree stays inside the public-audit file allowlist.
"""

PROFILES: dict[str, str] = {
    "kindle": """@page {
  margin: 0.5em;
}

p {
  orphans: 2;
  widows: 2;
  hyphens: auto;
  -webkit-hyphens: auto;
}

h1, h2, h3 {
  page-break-after: avoid;
  break-after: avoid;
}

img {
  max-width: 100%;
  height: auto;
}

a {
  text-decoration: none;
}

sup {
  line-height: 0;
}

nav ol {
  list-style: none;
  padding-left: 0;
}
""",
}
