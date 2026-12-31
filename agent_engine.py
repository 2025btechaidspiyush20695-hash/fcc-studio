"""FCC Studio — Antigravity-Style Autonomous Execution Engine.

Implements a reliable Plan -> Execute -> Verify -> Self-Repair loop:
  1. Blender 5.x Safe Runtime Preamble + AST static validation
  2. Real headless Blender dry-run verification (catches AttributeError/KeyError/TypeError)
  3. Automatic traceback-guided self-repair (up to 3 attempts)
  4. Verified .blend saved & opened live in Blender GUI (zero broken scenes!)
  5. General connected-apps agent loop with automatic error recovery
"""

from __future__ import annotations

import ast
import re
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from pc_control import (
    AGENT_SYSTEM_PROMPT,
    _blender_projects_dir,
    execute_action,
    extract_python_code,
    validate_python_syntax,
)
from providers import chat_completion

# Injected at the top of every Blender script so common Blender 3/4/5 API mismatches never crash
BLENDER_SAFE_PREAMBLE = """# --- FCC Studio Blender 5.x Safe Runtime Helpers ---
import bpy
import math
import random
from mathutils import Vector

def fcc_clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def fcc_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col

def fcc_link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj

def fcc_mat(name, color=(0.7, 0.7, 0.7), roughness=0.7, metallic=0.0, emission=None, emission_strength=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bsdf = n
                break
    if bsdf is not None:
        c = (*color[:3], 1.0) if len(color) == 3 else color
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = c
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = float(roughness)
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = float(metallic)
        if emission is not None and "Emission Color" in bsdf.inputs:
            ec = (*emission[:3], 1.0) if len(emission) == 3 else emission
            bsdf.inputs["Emission Color"].default_value = ec
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    return m

def fcc_assign_mat(obj, mat):
    if obj.data is None or not hasattr(obj.data, "materials"):
        return obj
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat
    return obj

def fcc_smooth(obj):
    if obj.type != "MESH" or obj.data is None:
        return obj
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj

def fcc_look_at(obj, target=(0.0, 0.0, 0.0)):
    direction = Vector(target) - obj.location
    if direction.length > 1e-6:
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj
# --- End FCC Studio Safe Helpers ---

"""

BLENDER_SYSTEM_PROMPT = """You are an elite Blender 5.x Technical Artist & Python (bpy) Architect.
Output ONLY complete, runnable Python code for Blender 5.x — NO prose, NO explanations, NO JSON.

Pre-loaded helpers are ALREADY available in scope (use them!):
- `fcc_clear_scene()` -> cleanly empties the scene
- `fcc_collection(name)` -> gets or creates a collection linked to the scene
- `fcc_link(obj, col)` -> moves object cleanly into `col`
- `fcc_mat(name, color=(r,g,b), roughness=0.7, metallic=0.0, emission=None, emission_strength=0.0)` -> safe Principled BSDF material
- `fcc_assign_mat(obj, mat)` -> safely attaches material to mesh object
- `fcc_smooth(obj)` -> safe smooth shading (NO use_auto_smooth!)
- `fcc_look_at(obj, target=(x,y,z))` -> aims camera or sun light cleanly

Hard Rules:
1. Call `fcc_clear_scene()` first.
2. NEVER use deprecated Blender 3.x APIs (`use_auto_smooth`, `inputs['Specular']`, `cycles.use_denoising`, `scene.render.engine = 'BLENDER_EEVEE_NEXT'`). If setting render engine, use `'BLENDER_EEVEE'` or `'CYCLES'`.
3. NEVER call `bpy.ops.wm.save_as_mainfile` or `bpy.ops.render.render` — FCC Studio handles saving & live launching automatically.
4. Build rich, impressive, well-proportioned geometry organized in collections (terrain, architecture/walls/gates/towers, roofs, props/trees, lighting, camera).
5. Always add a World background shader (soft sky/sunset/atmosphere), a Sun key light + fill/accent lights, and a Camera aimed at the focal point using `fcc_look_at(cam, target)`.
6. Keep code clean, modular, deterministic (`random.seed(42)`), and strictly under ~200 lines.
7. Output ONLY the Python code (inside ```python ... ``` or raw).
"""


def _static_blender_lint(code: str) -> list[str]:
    """Catch known fatal Blender 4.x/5.x deprecated patterns before launching Blender."""
    issues: list[str] = []
    if "use_auto_smooth" in code:
        issues.append("Deprecated API `use_auto_smooth` found (removed in Blender 4.1+/5.x). Use `fcc_smooth(obj)`.")
    if re.search(r"inputs\[['\"]Specular['\"]\]", code):
        issues.append("Deprecated BSDF input `'Specular'` found. Use `fcc_mat(...)` or `'Specular IOR Level'`.")
    if "BLENDER_EEVEE_NEXT" in code:
        issues.append("Use `'BLENDER_EEVEE'` instead of `'BLENDER_EEVEE_NEXT'` on Blender 5.x.")
    return issues


def _auto_patch_common_blender_issues(code: str) -> str:
    """Deterministic zero-cost fixes for the most common LLM Blender mistakes."""
    patched = code
    # Strip any manual save_as_mainfile calls so our verified path always saves cleanly
    patched = re.sub(r"^\s*bpy\.ops\.wm\.save_as_mainfile\([^)]*\)\s*$", "# (auto-save handled by FCC Studio)", patched, flags=re.MULTILINE)
    patched = patched.replace("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE")
    patched = re.sub(r"^\s*.*\.use_auto_smooth\s*=.*$", "# (removed deprecated use_auto_smooth)", patched, flags=re.MULTILINE)
    patched = re.sub(r"inputs\[['\"]Specular['\"]\]", "inputs['Specular IOR Level']", patched)
    return patched


def _extract_traceback_summary(output: str) -> str:
    if not output:
        return "Unknown Blender error"
    idx = output.rfind("Traceback (most recent call last):")
    if idx != -1:
        return output[idx:][:1800].strip()
    return output[-1200:].strip()


def _run_headless_verify(
    blender_exe: str,
    script_path: Path,
    blend_path: Path,
    timeout: int = 120,
) -> tuple[bool, str]:
    """Run script in headless Blender, auto-save .blend, and verify zero Python/runtime errors."""
    try:
        proc = subprocess.run(
            [blender_exe, "--background", "--python-exit-code", "1", "--python", str(script_path)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")).strip()
        has_tb = "Traceback (most recent call last):" in out
        blend_ok = blend_path.exists() and blend_path.stat().st_size > 1024
        ok = (proc.returncode == 0) and (not has_tb) and blend_ok
        if ok:
            return True, out[-600:]
        if not blend_ok and not has_tb and proc.returncode == 0:
            return False, "Script ran without traceback but did not produce a valid .blend file."
        return False, _extract_traceback_summary(out)
    except subprocess.TimeoutExpired:
        return False, f"Headless Blender verification timed out after {timeout}s."
    except Exception as exc:
        return False, f"Failed to execute Blender: {exc}"


def _make_slug(prompt: str) -> str:
    stop = {"use", "blender", "and", "to", "a", "an", "the", "of", "in", "for", "make", "create", "build", "me", "please", "with", "my", "on", "krke", "ek", "banao", "bana", "karo", "jaisa", "hai"}
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", (prompt or "").lower()) if w not in stop]
    slug = "_".join(words[:4]) if words else "scene"
    return f"{slug}_{int(time.time()) % 10000}"


def execute_blender_task(
    cfg: dict[str, Any],
    order: str,
    model: str,
    effort: str | None,
    get_blender_exe: Callable[[], str | None],
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Autonomous Plan -> Generate -> Lint -> Headless Blender Verify -> Self-Repair -> Live Launch."""
    t_start = time.perf_counter()
    steps: list[dict[str, Any]] = []
    b_exe = get_blender_exe()
    if not b_exe:
        return {
            "ok": False,
            "reply": "Blender executable nahi mila. Connect Apps tab mein `blender.exe` path set karo.",
            "actions": [{"ok": False, "action": "blender_verify", "summary": "Blender executable not found"}],
            "model": model,
            "effort": effort or "auto",
        }

    background_only = bool(re.search(r"\b(background|headless|without opening|no gui)\b", (order or "").lower()))
    proj_dir = _blender_projects_dir()
    slug = _make_slug(order)
    script_path = proj_dir / f"{slug}.py"
    blend_path = proj_dir / f"{slug}.blend"

    last_code = ""
    last_err = ""
    last_thinking = ""
    used_model = model
    used_effort = effort or "auto"
    verified = False

    for attempt in range(1, max_attempts + 1):
        if attempt == 1:
            user_msg = (
                f"Create a rich, impressive, complete 3D Blender scene for this request:\n{order}\n\n"
                "Use the pre-loaded `fcc_*` helpers. Output ONLY complete Python code."
            )
        else:
            user_msg = (
                f"ATTEMPT {attempt}: Your previous Blender 5.x script FAILED verification.\n"
                f"Original request: {order}\n\n"
                f"EXACT ERROR / TRACEBACK:\n{last_err[:1800]}\n\n"
                f"Previous script (body):\n{last_code[:7000]}\n\n"
                "Fix the exact error and return the FULL, corrected, complete Python code only."
            )

        res = chat_completion(
            cfg=cfg,
            requested_model=model,
            messages=[{"role": "user", "content": user_msg}],
            system=BLENDER_SYSTEM_PROMPT,
            max_tokens=16384,
            reasoning_effort=effort,
            timeout=0,
        )
        used_model = res.get("model", used_model)
        used_effort = res.get("effort", used_effort)
        if res.get("thinking"):
            last_thinking = res["thinking"]

        if not res.get("ok"):
            last_err = str(res.get("error") or "LLM call failed")
            steps.append({"ok": False, "action": f"attempt_{attempt}_llm", "summary": f"Attempt {attempt} LLM error: {last_err[:140]}"})
            continue

        body_code = extract_python_code(res.get("text", ""))
        body_code = _auto_patch_common_blender_issues(body_code)
        last_code = body_code

        # 1. Syntax check
        ok_syn, syn_err = validate_python_syntax(body_code)
        if not ok_syn:
            last_err = f"Syntax verification failed: {syn_err}"
            steps.append({"ok": False, "action": f"attempt_{attempt}_syntax", "summary": f"Attempt {attempt}: {syn_err} (auto-repairing...)"})
            continue

        # 2. Static lint check (warning/fix)
        lint_issues = _static_blender_lint(body_code)
        if lint_issues:
            last_err = "\n".join(lint_issues)
            steps.append({"ok": False, "action": f"attempt_{attempt}_lint", "summary": f"Attempt {attempt}: {lint_issues[0]}"})
            continue

        # 3. Assemble final script with Safe Preamble + Auto-save .blend
        blend_esc = str(blend_path).replace("\\", "\\\\")
        save_footer = (
            "\n\n# --- Auto-saved & verified by FCC Studio ---\n"
            f"bpy.ops.wm.save_as_mainfile(filepath=r'{blend_esc}')\n"
            "print('FCC_BLENDER_VERIFY_OK')\n"
        )
        full_script = BLENDER_SAFE_PREAMBLE + body_code + save_footer
        script_path.write_text(full_script, encoding="utf-8")

        # 4. Real headless Blender dry-run verification!
        ok_run, run_out = _run_headless_verify(b_exe, script_path, blend_path, timeout=120)
        if ok_run:
            verified = True
            steps.append({
                "ok": True,
                "action": "blender_verify",
                "summary": f"Attempt {attempt}: Verified 0 errors in Blender 5.x headless -> saved {blend_path.name}",
                "scriptPath": str(script_path),
                "blendPath": str(blend_path),
            })
            break
        else:
            last_err = run_out
            steps.append({
                "ok": False,
                "action": f"attempt_{attempt}_verify",
                "summary": f"Attempt {attempt}: Blender runtime error caught -> auto-repairing...",
            })

    total_ms = round((time.perf_counter() - t_start) * 1000, 1)

    if not verified:
        return {
            "ok": False,
            "reply": (
                f"Blender script {max_attempts} attempts ke baad verify nahi ho paya.\n\n"
                f"**Last Error:**\n```\n{last_err[:600]}\n```\n\n"
                "Model dropdown mein `qwen/qwen4-35b-a3b` ya `moonshotai/kimi-k3.1-pro` choose karke try karo."
            ),
            "actions": steps,
            "model": used_model,
            "effort": used_effort,
            "thinking": last_thinking,
            "latencyMs": total_ms,
        }

    # 5. Open the VERIFIED .blend file live inside Blender GUI!
    if not background_only:
        try:
            subprocess.Popen(
                [b_exe, str(blend_path)],
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            steps.append({
                "ok": True,
                "action": "open_blender_gui",
                "summary": f"Opened verified scene in Blender GUI: {blend_path.name}",
            })
        except Exception as exc:
            steps.append({"ok": False, "action": "open_blender_gui", "summary": f"Could not launch GUI: {exc}"})

    reply = (
        f"Done! **{slug}** scene ko **Blender 5.x mein verify (0 errors)** karke tumhare samne open kar diya hai!\n\n"
        f"- **Verified `.blend`:** `{blend_path}`\n"
        f"- **Source Script:** `{script_path}`\n"
        f"- **Blender:** `{b_exe}`\n"
        f"- **Total Time:** `{round(total_ms / 1000, 1)}s` · **Effort:** `{used_effort.upper()}`\n\n"
        "Poora 3D scene ready hai — kuch copy-paste karne ki zaroorat nahi."
    )
    return {
        "ok": True,
        "reply": reply,
        "actions": steps,
        "model": used_model,
        "effort": used_effort,
        "thinking": last_thinking,
        "latencyMs": total_ms,
    }


def _extract_json(raw: str) -> dict[str, Any] | None:
    import json

    txt = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", txt, re.DOTALL)
    if fence:
        try:
            return json.loads(fence.group(1))
        except Exception:
            pass
    s = txt.find("{")
    e = txt.rfind("}")
    if s != -1 and e != -1 and e > s:
        try:
            return json.loads(txt[s : e + 1])
        except Exception:
            pass
    return None


def _clean_reply(raw_text: str) -> str:
    import json

    txt = (raw_text or "").strip()
    # Even if prose precedes a JSON block containing "reply"/"actions", NEVER leak raw/truncated JSON!
    if ('"reply"' in txt and '"actions"' in txt) or '"run_blender_script"' in txt or (txt.startswith("{") and '"reply"' in txt):
        m = re.search(r'"reply"\s*:\s*"((?:\\.|[^"\\])*)"', txt)
        if m:
            try:
                return json.loads(f'"{m.group(1)}"')
            except Exception:
                return m.group(1)
        return "Response truncate ho gaya tha — please apna Blender/PC order dobara bhejo (main ab direct safe pipeline se verify karke run karunga)."
    return txt


def execute_agent_task(
    cfg: dict[str, Any],
    messages: list[dict[str, Any]],
    system_extra: str,
    output_dir: Path,
    apps_ctx: dict[str, Any],
    model: str,
    effort: str | None,
    auto_exec: bool = True,
) -> dict[str, Any]:
    """Autonomous multi-step PC/connected-apps loop with 1 automatic error-recovery pass."""
    t0 = time.perf_counter()
    full_sys = (
        AGENT_SYSTEM_PROMPT
        + "\n\nLanguage Rule: ALWAYS reply in the exact language the user wrote in (English or Hinglish). Never switch to Korean, Chinese, or Japanese unless the user explicitly writes in that language."
        + "\n\nNote: The user's Desktop folder on this PC is D:\\Desktop (use 'D:\\Desktop\\...' when creating/editing/moving Desktop files or folders)."
        + "\n\n"
        + system_extra
    )
    res = chat_completion(
        cfg=cfg,
        requested_model=model,
        messages=messages[-6:],
        system=full_sys,
        max_tokens=8192,
        reasoning_effort=effort,
        timeout=0,
    )
    if not res.get("ok"):
        return {
            "ok": False,
            "error": res.get("error", "Agent planning failed"),
            "reply": f"Error: {res.get('error', 'Agent planning failed')}",
            "actions": [],
            "model": model,
            "effort": effort or "auto",
        }

    plan = _extract_json(res.get("text", "")) or {"reply": _clean_reply(res.get("text", "")), "actions": []}
    planned_actions = plan.get("actions") if isinstance(plan.get("actions"), list) else []
    executed: list[dict[str, Any]] = []

    if auto_exec:
        for act in planned_actions[:8]:
            if isinstance(act, dict):
                executed.append(execute_action(act, output_dir, apps_ctx=apps_ctx))

        # Automatic 1-pass self-repair if any action failed
        failed = [e for e in executed if not e.get("ok")]
        if failed:
            repair_prompt = (
                "Some actions failed during execution. Fix them and return ONLY the corrected JSON plan.\n"
                f"Failed results: {failed}\n"
                f"All executed so far: {executed}"
            )
            rep = chat_completion(
                cfg=cfg,
                requested_model=model,
                messages=[*messages[-3:], {"role": "user", "content": repair_prompt}],
                system=full_sys,
                max_tokens=8192,
                reasoning_effort=effort,
                timeout=0,
            )
            if rep.get("ok"):
                rplan = _extract_json(rep.get("text", ""))
                if rplan and isinstance(rplan.get("actions"), list):
                    for ract in rplan["actions"][:4]:
                        if isinstance(ract, dict):
                            executed.append(execute_action(ract, output_dir, apps_ctx=apps_ctx))
                    if rplan.get("reply"):
                        plan["reply"] = rplan["reply"]

    return {
        "ok": True,
        "reply": _clean_reply(str(plan.get("reply") or "Done!")),
        "plannedActions": planned_actions,
        "actions": executed,
        "model": res.get("model", model),
        "effort": res.get("effort", effort or "auto"),
        "thinking": res.get("thinking", ""),
        "latencyMs": round((time.perf_counter() - t0) * 1000, 1),
    }
