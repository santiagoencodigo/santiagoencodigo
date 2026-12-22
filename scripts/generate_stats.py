import html
import json
import os
import urllib.request
from datetime import datetime, timezone

USERNAME = os.environ.get("GITHUB_USERNAME", "santiagoencodigo")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUTPUT_PATH = "assets/stats.svg"


def github_request(url, query=None):
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "User-Agent": f"{USERNAME}-stats-generator",
        "Accept": "application/vnd.github.v3+json",
    }
    data = json.dumps({"query": query}).encode("utf-8") if query else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_stats():
    graphql_query = f"""
    query {{
      user(login: "{USERNAME}") {{
        repositories(first: 100, ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER], isFork: false) {{
          totalCount
          nodes {{
            stargazerCount
            languages(first: 50, orderBy: {{field: SIZE, direction: DESC}}) {{
              edges {{
                size
                node {{
                  name
                  color
                }}
              }}
            }}
          }}
        }}
        contributionsCollection {{
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          restrictedContributionsCount
        }}
      }}
    }}
    """
    res = github_request("https://api.github.com/graphql", query=graphql_query)
    if "errors" in res:
        raise RuntimeError(f"GraphQL error: {res['errors']}")

    user = res["data"]["user"]

    repos = user["repositories"]["nodes"]
    total_repos = user["repositories"]["totalCount"]
    total_stars = sum(repo["stargazerCount"] for repo in repos)

    contrib = user["contributionsCollection"]
    total_commits = (
        contrib["totalCommitContributions"]
        + contrib["restrictedContributionsCount"]
    )
    total_prs = contrib["totalPullRequestContributions"]
    total_issues = contrib["totalIssueContributions"]

    lang_sizes = {}
    lang_colors = {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            size = edge["size"]
            if size <= 0:
                continue
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#8b949e"
            lang_sizes[name] = lang_sizes.get(name, 0) + size
            lang_colors[name] = color

    total_bytes = sum(lang_sizes.values()) or 1
    sorted_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)

    all_langs = [
        (name, (size / total_bytes) * 100, lang_colors[name], size)
        for name, size in sorted_langs
    ]

    return {
        "repos": total_repos,
        "stars": total_stars,
        "commits": total_commits,
        "prs": total_prs,
        "issues": total_issues,
        "total_bytes": total_bytes,
        "langs": all_langs,
    }


def render_svg(stats):
    safe_username = html.escape(USERNAME)
    langs = stats["langs"]
    total_bytes = stats["total_bytes"] or 1

    # 1. Barra apilada estilo GitHub (430px de ancho, de x=25 a 455)
    bar_svg = ""
    current_x = 25.0
    bar_width = 430.0
    for name, pct, color, size in langs:
        seg_w = (size / total_bytes) * bar_width
        if seg_w > 0:
            bar_svg += (
                f'<rect x="{current_x:.2f}" y="162" width="{seg_w:.2f}" '
                f'height="8" fill="{html.escape(color)}" />'
            )
            current_x += seg_w

    # 2. Grilla de 2 columnas para todos los lenguajes
    langs_grid_svg = ""
    row_height = 24
    for idx, (name, pct, color, size) in enumerate(langs):
        col = idx % 2
        row = idx // 2
        x = 25 if col == 0 else 250
        y = 194 + row * row_height

        display_name = name if len(name) <= 15 else name[:14] + "…"
        safe_name = html.escape(display_name)
        safe_color = html.escape(color)
        # Importante: escapar "<" como "&lt;" para no romper el XML del SVG
        pct_str = f"{pct:.1f}%" if pct >= 0.1 else "&lt;0.1%"

        langs_grid_svg += f"""
        <circle cx="{x + 5}" cy="{y - 4}" r="4.5" fill="{safe_color}" />
        <text x="{x + 15}" y="{y}" class="lang-text">{safe_name}</text>
        <text x="{x + 205}" y="{y}" text-anchor="end" class="lang-pct">{pct_str}</text>
        """

    rows = max(1, (len(langs) + 1) // 2)
    grid_bottom = 194 + (rows - 1) * row_height
    svg_height = max(225, grid_bottom + 32)
    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="{svg_height}" viewBox="0 0 480 {svg_height}" fill="none">
  <style>
    .bg {{ fill: #0d1117; stroke: #30363d; stroke-width: 1px; }}
    .title {{ font: 600 16px 'Segoe UI', Ubuntu, Sans-Serif; fill: #58a6ff; }}
    .label {{ font: 400 13px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c9d1d9; }}
    .value {{ font: 700 13px 'Segoe UI', Ubuntu, Sans-Serif; fill: #f0f6fc; }}
    .section {{ font: 600 12px 'Segoe UI', Ubuntu, Sans-Serif; fill: #8b949e; letter-spacing: 0.5px; }}
    .lang-text {{ font: 400 12px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c9d1d9; }}
    .lang-pct {{ font: 600 12px 'Segoe UI', Ubuntu, Sans-Serif; fill: #8b949e; }}
    .footer {{ font: 400 10px 'Segoe UI', Ubuntu, Sans-Serif; fill: #484f58; }}
  </style>

  <rect x="0.5" y="0.5" width="479" height="{svg_height - 1}" rx="10" class="bg" />

  <text x="25" y="34" class="title">{safe_username} · GitHub Stats</text>
  <line x1="25" y1="48" x2="455" y2="48" stroke="#21262d" stroke-width="1" />

  <!-- Columna Izquierda -->
  <text x="25" y="75" class="label">Commits (último año):</text>
  <text x="195" y="75" class="value">{stats['commits']}</text>

  <text x="25" y="102" class="label">Repositorios (propios/colab):</text>
  <text x="195" y="102" class="value">{stats['repos']}</text>

  <!-- Columna Derecha -->
  <text x="255" y="75" class="label">Stars recibidas:</text>
  <text x="435" y="75" class="value">{stats['stars']}</text>

  <text x="255" y="102" class="label">Pull Requests:</text>
  <text x="435" y="102" class="value">{stats['prs']}</text>

  <line x1="25" y1="125" x2="455" y2="125" stroke="#21262d" stroke-width="1" />
  <text x="25" y="148" class="section">LENGUAJES ({len(langs)})</text>

  <!-- Barra proporcional -->
  <clipPath id="bar-clip">
    <rect x="25" y="162" width="430" height="8" rx="4" />
  </clipPath>
  <g clip-path="url(#bar-clip)">
    <rect x="25" y="162" width="430" height="8" fill="#21262d" />
    {bar_svg}
  </g>

  <!-- Grilla de todos los lenguajes -->
  {langs_grid_svg}

  <text x="455" y="{svg_height - 12}" text-anchor="end" class="footer">Actualizado: {updated_at} UTC</text>
</svg>
"""


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    data = get_stats()
    svg_content = render_svg(data)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg_content)
    print(
        f"SVG generado exitosamente en {OUTPUT_PATH} con {len(data['langs'])} lenguajes."
    )