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
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {{
          totalCount
          nodes {{
            stargazerCount
            languages(first: 5, orderBy: {{field: SIZE, direction: DESC}}) {{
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
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#58a6ff"
            lang_sizes[name] = lang_sizes.get(name, 0) + edge["size"]
            lang_colors[name] = color

    top_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)[:3]
    total_bytes = sum(size for _, size in top_langs) or 1
    top_langs_pct = [
        (name, round((size / total_bytes) * 100, 1), lang_colors[name])
        for name, size in top_langs
    ]

    return {
        "repos": total_repos,
        "stars": total_stars,
        "commits": total_commits,
        "prs": total_prs,
        "issues": total_issues,
        "top_langs": top_langs_pct,
    }


def render_svg(stats):
    safe_username = html.escape(USERNAME)
    langs_svg = ""
    x_offset = 25
    for name, pct, color in stats["top_langs"]:
        safe_name = html.escape(name)
        safe_color = html.escape(color)
        langs_svg += f"""
        <circle cx="{x_offset}" cy="178" r="5" fill="{safe_color}" />
        <text x="{x_offset + 12}" y="182" class="lang-text">{safe_name} ({pct}%)</text>
        """
        x_offset += 140

    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    return f"""<svg width="480" height="210" viewBox="0 0 480 210" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    .bg {{ fill: #0d1117; stroke: #30363d; stroke-width: 1px; rx: 10px; }}
    .title {{ font: 600 16px 'Segoe UI', Ubuntu, Sans-Serif; fill: #58a6ff; }}
    .label {{ font: 400 13px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c9d1d9; }}
    .value {{ font: 700 13px 'Segoe UI', Ubuntu, Sans-Serif; fill: #f0f6fc; }}
    .section {{ font: 600 12px 'Segoe UI', Ubuntu, Sans-Serif; fill: #8b949e; text-transform: uppercase; letter-spacing: 0.5px; }}
    .lang-text {{ font: 400 12px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c9d1d9; }}
    .footer {{ font: 400 10px 'Segoe UI', Ubuntu, Sans-Serif; fill: #484f58; }}
  </style>

  <rect x="0.5" y="0.5" width="479" height="209" class="bg" />

  <text x="25" y="34" class="title">{safe_username} · GitHub Stats</text>
  <line x1="25" y1="48" x2="455" y2="48" stroke="#21262d" stroke-width="1" />

  <!-- Columna Izquierda -->
  <text x="25" y="75" class="label">Commits (último año):</text>
  <text x="195" y="75" class="value">{stats['commits']}</text>

  <text x="25" y="102" class="label">Repositorios propios:</text>
  <text x="195" y="102" class="value">{stats['repos']}</text>

  <!-- Columna Derecha -->
  <text x="255" y="75" class="label">Stars recibidas:</text>
  <text x="415" y="75" class="value">{stats['stars']}</text>

  <text x="255" y="102" class="label">Pull Requests:</text>
  <text x="415" y="102" class="value">{stats['prs']}</text>

  <line x1="25" y1="125" x2="455" y2="125" stroke="#21262d" stroke-width="1" />
  <text x="25" y="150" class="section">Top Lenguajes</text>
  {langs_svg}

  <text x="455" y="198" text-anchor="end" class="footer">Actualizado: {updated_at} UTC</text>
</svg>
"""


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    data = get_stats()
    svg_content = render_svg(data)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg_content)
    print(f"SVG generado exitosamente en {OUTPUT_PATH}")