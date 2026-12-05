"""Approval gate glue for GitHub Actions (uses the gh CLI with GH_TOKEN).

    python scripts/approval.py open              # after a preview run: release with preview + thumbs, approval issue
    python scripts/approval.py decide            # on an issue comment: /approve or /reject <notes>
    python scripts/approval.py deliver <dir>     # after the full render: attach video, comment, close issue
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "lrocha5/yt-history-pipeline")


def gh(*args: str, check: bool = True) -> str:
    return subprocess.run(["gh", *args], check=check, capture_output=True, text=True).stdout.strip()


def output(**kv) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        for k, v in kv.items():
            f.write(f"{k}={v}\n")


def asset_url(tag: str, name: str) -> str:
    return f"https://github.com/{REPO}/releases/download/{tag}/{name}"


def open_issue() -> None:
    smoke = os.environ.get("SMOKE") == "true"
    if smoke:
        d = max((ROOT / "episodes").glob("*render-test*"), key=lambda p: p.stat().st_mtime)
        info = {"episode_dir": str(d.relative_to(ROOT)), "title": "Smoke test: cena do Geta", "words": 0}
        video = d / "final.mp4"
    else:
        pj = max((ROOT / "episodes").glob("*/preview.json"), key=lambda p: p.stat().st_mtime)
        info, d = json.loads(pj.read_text()), pj.parent
        video = d / "preview.mp4"
    tag = f"preview-{os.environ.get('GITHUB_RUN_ID', dt.datetime.now().strftime('%Y%m%d%H%M'))}"
    files = [str(video)] + [str(p) for p in sorted(d.glob("thumbnail*.png"))]
    gh("release", "create", tag, *files, "--prerelease", "--title", f"Preview: {info['title']}",
       "--notes", f"Preview for approval. Episode dir: {info['episode_dir']}")
    thumbs = "\n".join(f"![{p.name}]({asset_url(tag, p.name)})" for p in sorted(d.glob("thumbnail*.png")))
    body = f"""## {info['title']}

### ▶️ [Assistir a prévia]({asset_url(tag, video.name)})

{f"Roteiro completo: **{info['words']} palavras** (~{info.get('est_minutes')} min), {info.get('segments')} trechos, {info.get('shots')} ilustrações. Prévia: {info.get('preview_seconds')} s." if info['words'] else "Teste com a cena-amostra (não é um episódio)."}

### Thumbnails (principal + 2 variações)
{thumbs}

---
{"**Responda com um comentário:**" if not smoke else ""}
{"- `/approve` → renderiza o vídeo completo para revisão, sem publicar" if not smoke else ""}
{"- `/reject o que mudar` → seu comentário vira regra para os próximos roteiros e uma nova prévia é gerada" if not smoke else ""}
{"- `/rerender` → refaz só a prévia com o mesmo roteiro (útil depois de ajustes visuais)" if not smoke else ""}

Run: {os.environ.get('RUN_URL', '')}
<!-- episode_dir: {info['episode_dir']} -->
<!-- tag: {tag} -->
"""
    label = "smoke" if smoke else "approval"
    gh("label", "create", label, "--color", "B3262A", "--force")
    url = gh("issue", "create", "--title", ("Smoke test" if smoke else "Aprovar prévia") + f": {info['title']}",
             "--label", label, "--body", body)
    print("issue:", url)


def decide() -> None:
    body, comment = os.environ["ISSUE_BODY"], os.environ["COMMENT"].strip()
    num = os.environ["ISSUE_NUMBER"]
    m = re.search(r"episode_dir:\s*(\S+)", body)
    if not m:
        sys.exit("episode_dir marker not found in issue body")
    ep = m.group(1)
    sys.path.insert(0, str(ROOT))
    from pipeline import script as scr
    script = json.loads((ROOT / ep / "script.json").read_text())
    topic = next((t for t in scr.load_topics()["topics"] if t["id"] == script["id"]), {})
    if topic.get("status") != "awaiting_approval" or topic.get("episode_dir") != ep:
        print("Ignoring stale feedback: this episode is not awaiting preview review.")
        output(action="skip")
        return
    if comment.startswith("/rerender"):
        gh("workflow", "run", "daily-episode.yml", "-f", f"episode_dir={ep}")
        gh("issue", "comment", num, "--body", "Refazendo a prévia com o mesmo roteiro. Uma nova issue chega quando ficar pronta.")
        gh("issue", "close", num)
        output(action="rerender", episode_dir=ep)
        return
    if comment.startswith("/approve"):
        gh("issue", "comment", num, "--body", f"Aprovado. Renderizando o episódio completo (~3 h). Acompanhe: {os.environ.get('RUN_URL', '')}")
        output(action="approve", episode_dir=ep)
        return
    notes = comment[len("/reject"):].strip() or "(sem nota)"
    fb = ROOT / "channel" / "feedback.md"
    lines = fb.read_text().splitlines()
    entry = f"- {dt.date.today().isoformat()} ({script['id']}): {notes}"
    idx = next((i for i, l in enumerate(lines) if l.startswith("- ")), len(lines))
    lines.insert(idx, entry)
    fb.write_text("\n".join(lines) + "\n")
    data = scr.load_topics()
    for t in data["topics"]:
        if t["id"] == script["id"]:
            t["status"] = "todo"
            t.pop("episode_dir", None)
    scr.save_topics(data)
    gh("issue", "comment", num, "--body", "Rejeitado. Sua nota foi salva em `channel/feedback.md` e vale para todos os roteiros. "
                                          "O tema voltou para a fila e uma nova prévia já está sendo gerada.")
    gh("issue", "close", num)
    output(action="reject", episode_dir=ep)


def deliver(ep: str) -> None:
    body, num = os.environ["ISSUE_BODY"], os.environ["ISSUE_NUMBER"]
    tag = re.search(r"tag:\s*(\S+)", body).group(1)
    d = ROOT / ep
    files = [str(d / "final.mp4")] + [str(p) for p in sorted(d.glob("thumbnail*.png"))]
    gh("release", "upload", tag, *files, "--clobber")
    res = json.loads((d / "result.json").read_text()) if (d / "result.json").exists() else {}
    where = res.get("url") or res.get("folder") or "artifact do workflow"
    gh("issue", "comment", num, "--body",
       f"Pronto. 🎬 [Vídeo completo]({asset_url(tag, 'final.mp4')}) · publicação: {res.get('mode', 'none')} → {where}"
       f" · agendado para {res.get('publish_at', '-')}")
    gh("issue", "close", num)


if __name__ == "__main__":
    {"open": open_issue, "decide": decide, "deliver": lambda: deliver(sys.argv[2])}[sys.argv[1]]()
