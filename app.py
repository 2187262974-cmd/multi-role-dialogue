"""
多角色对话系统 — Web应用主入口 (v2.0 异步加速版)
优化：SSE流式推送 + 上下文压缩 + 异步非阻塞
"""

import asyncio
import json
import os
import threading
import time
from flask import Flask, render_template, request, jsonify, Response

from config import Config
from llm_client import LLMClient
from role_engine import RoleManager, Character
from dialogue_engine import DialogueEngine

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)

# 全局状态
role_manager = RoleManager()
role_manager.load_defaults()
engine: DialogueEngine = None

# SSE 流式输出队列（跨线程安全）
_stream_queue: list[dict] = []
_stream_lock = threading.Lock()


def _emit_stream(event_type: str, data: dict):
    """线程安全地向流队列添加事件"""
    global _stream_queue
    with _stream_lock:
        _stream_queue.append({
            "event": event_type,
            "data": data,
            "time": time.time(),
        })


# ═════════ 页面路由 ════════

@app.route("/")
def index():
    return render_template("index.html")


# ═════════ API: 系统信息 ════════

@app.route("/api/status")
def api_status():
    client = LLMClient()
    return jsonify({
        "backend": client.backend_name,
        "backend_type": Config.get_active_backend(),
        "ready": Config.is_backend_ready(),
        "roles_count": role_manager.count,
        "default_roles_count": 5,
        "version": "2.0-async",
    })

@app.route("/api/test-connection", methods=["POST"])
def api_test_connection():
    client = LLMClient()
    ok, msg = client.test_connection()
    return jsonify({"ok": ok, "message": msg})


# ═════════ API: 角色管理 ════════

@app.route("/api/roles")
def api_get_roles():
    return jsonify({"roles": role_manager.get_all_dicts(), "count": role_manager.count})

@app.route("/api/roles/reset", methods=["POST"])
def api_reset_roles():
    role_manager.load_defaults()
    return jsonify({"ok": True, "message": "已重置为默认5角色", "roles": role_manager.get_all_dicts()})

@app.route("/api/roles/add", methods=["POST"])
def api_add_role():
    data = request.json
    required = ["id","name","persona","knowledge","style","position","boundaries"]
    if not all(k in data for k in required):
        return jsonify({"ok":False,"message":f"缺少字段:{[k for k in required if k not in data]}"}),400
    char = Character(**{k:data[k] for k in required})
    ok = role_manager.add_custom(char)
    if not ok:
        return jsonify({"ok":False,"message":f"角色ID '{data['id']}' 已存在"}),400
    return jsonify({"ok":True,"message":f"角色 {data['name']} 添加成功","role":char.to_dict()})

@app.route("/api/roles/remove/<role_id>", methods=["DELETE"])
def api_remove_role(role_id):
    ok = role_manager.remove_role(role_id)
    if not ok:
        return jsonify({"ok":False,"message":f"未找到角色ID '{role_id}'"}),404
    return jsonify({"ok":True,"message":f"角色 {role_id} 已删除"})

@app.route("/api/roles/update", methods=["PUT"])
def api_update_role():
    data = request.json
    required = ["id","name","persona","knowledge","style","position","boundaries"]
    if not all(k in data for k in required):
        return jsonify({"ok":False,"message":"缺少必要字段"}),400
    char = Character(**{k:data[k] for k in required})
    ok = role_manager.replace_role(char)
    if not ok:
        role_manager.add_custom(char)
        return jsonify({"ok":True,"message":f"角色 {char.name} 新增成功","action":"created"})
    return jsonify({"ok":True,"message":f"角色 {char.name} 更新成功","action":"updated"})


# ═════════ API: Skill导入 ════════

@app.route("/api/skills/discover")
def api_discover_skills():
    try:
        from skill_importer import SkillImporter
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        importer = SkillImporter(skills_base_dir=base)
        skills = importer.discover_skills()
        existing_ids = [r.id for r in role_manager.roles]
        for sk in skills:
            mp = os.path.join(sk["dir"], "_meta.json")
            if os.path.exists(mp):
                try:
                    with open(mp, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                    bn = meta.get("name", sk["name"]).split("-")[0]
                    pid = f"{bn[0].upper() if bn else 'S'}{abs(hash(sk['dir']))%100:02d}"
                    sk["predicted_id"] = pid
                    sk["already_imported"] = pid in existing_ids
                except Exception:
                    sk["already_imported"] = False
            else:
                sk["already_imported"] = False
        return jsonify({"skills":skills, "count":len(skills)})
    except Exception as e:
        return jsonify({"ok":False,"message":str(e),"skills":[]}),500

@app.route("/api/skills/import", methods=["POST"])
def api_import_skills():
    data = request.json or {}
    dirs = data.get("dirs", [])
    if not dirs:
        return jsonify({"ok":False,"message":"未指定要导入的skill目录"}),400
    if isinstance(dirs, str):
        dirs = [dirs]
    imported = 0; detailed = []
    for sd in dirs:
        ok, msg, ch = role_manager.import_from_skill_dir(sd)
        detailed.append({"dir":sd, "ok":ok, "message":msg})
        if ok:
            imported += 1
    return jsonify({"ok":True, "imported":imported, "total":len(dirs), "results":detailed, "roles":role_manager.get_all_dicts()})

@app.route("/api/skills/preview/<path:skill_dir>")
def api_preview_skill(skill_dir):
    try:
        from skill_importer import SkillImporter
        r = SkillImporter().import_skill(skill_dir)
        if r.character:
            return jsonify({"ok":True,"character":r.character.to_dict(),"warnings":r.warnings})
        return jsonify({"ok":False,"warnings":r.warnings}),400
    except Exception as e:
        return jsonify({"ok":False,"message":str(e)}),500


# ═════════ API: 对话控制（加速版）═════════

@app.route("/api/dialogue/start", methods=["POST"])
def api_start_dialogue():
    global engine, _stream_queue
    data = request.json or {}
    topic = (data.get("topic") or "").strip()
    if not topic:
        return jsonify({"ok":False,"message":"请输入讨论主题！"}),400
    mode = data.get("mode","discussion")
    rounds = min(int(data.get("rounds",5)),20)
    per_round = int(data.get("roles_per_round",3))
    rules = data.get("custom_rules","")

    if mode=="debate":
        pro_ids=data.get("pro_ids",[]); con_ids=data.get("con_ids",[])
        if pro_ids and con_ids:
            role_manager.set_debate_teams(pro_ids,con_ids)

    try:
        engine = DialogueEngine(role_manager)
        engine.configure(topic=topic, mode=mode, rounds=rounds, roles_per_round=per_round, custom_rules=rules)
    except Exception as e:
        return jsonify({"ok":False,"message":f"引擎初始化失败: {str(e)}"}),500

    # 重置流队列
    with _stream_lock:
        _stream_queue.clear()

    return jsonify({"ok":True,**engine.get_session_info()})


@app.route("/api/dialogue/run", methods=["POST"])
def api_run_dialogue():
    """
    启动异步对话（带 SSE 流式推送）
    前端可通过 /api/dialogue/stream 接收实时事件
    也可继续用 /api/dialogue/poll 轮询（兼容模式）
    """
    global engine, _stream_queue

    if engine is None:
        return jsonify({"ok":False,"message":"请先启动会话（调用 /api/dialogue/start）"}),400

    # 清空流队列
    with _stream_lock:
        _stream_queue.clear()

    def run_async():
        """后台线程中运行异步对话"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def on_stream_chunk(chunk: str):
            _emit_stream("chunk", {"text": chunk})

        async def on_round_complete(round_data: dict):
            _emit_stream("round_complete", {
                "round": round_data["round"],
                "speaker_names": round_data["speaker_names"],
                "utterances": round_data["utterances"],
                "timestamp": round_data["timestamp"],
            })

        try:
            result = loop.run_until_complete(
                engine.run_full_session(
                    on_round_complete=on_round_complete,
                    on_stream_chunk=on_stream_chunk,
                )
            )
            _emit_stream("session_complete", {
                "total_rounds": len(result),
                "message": "全部对话已完成",
            })
        except Exception as e:
            _emit_stream("error", {"message": f"对话执行异常: {str(e)}"})
        finally:
            loop.close()

    threading.Thread(target=run_async, daemon=True).start()
    return jsonify({
        "ok":True,
        "message":"对话已在后台启动（支持流式输出）",
        "stream_url": "/api/dialogue/stream",
    })


@app.route("/api/dialogue/stream")
def api_dialogue_stream():
    """
    SSE (Server-Sent Events) 端点 — 实时推送对话内容
    事件类型：
      - chunk:         每个文本片段（打字机效果）
      - round_complete: 一轮完成（结构化数据）
      - error:         错误信息
      - session_complete: 全部完成
    """
    def generate():
        last_poll_time = time.time()
        while True:
            # 从队列取出所有待发送事件
            events_to_send = []
            with _stream_lock:
                if _stream_queue:
                    events_to_send = _stream_queue.copy()
                    _stream_queue.clear()

            if events_to_send:
                for evt in events_to_send:
                    payload = json.dumps(evt["data"], ensure_ascii=False)
                    yield f"event: {evt['event']}\ndata: {payload}\n\n"
            else:
                # 无新数据时，检查会话是否已结束
                global engine
                if engine and not engine.is_running and engine.current_round > 0:
                    # 发送 keepalive 后再等一下看有没有后续事件
                    yield f": keepalive\n\n"
                    time.sleep(0.3)  # 300ms 短间隔轮询
                    continue

            # 控制发送频率，避免忙等待
            time.sleep(0.15)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 禁止 nginx 缓冲
            "Connection": "keep-alive",
        },
    )


@app.route("/api/dialogue/poll")
def api_poll_dialogue():
    """兼容轮询接口（保留给不支持 SSE 的客户端）"""
    global engine
    if engine is None:
        return jsonify({"running":False,"rounds":[],"info":None})
    info=engine.get_session_info()
    rd=[]
    for r in engine.get_rounds():
        rd.append({"round":r["round"],"speaker_names":r["speaker_names"],
                   "utterances":r["utterances"],"timestamp":r["timestamp"]})
    return jsonify({"running":engine.is_running,"info":info,"rounds":rd})


@app.route("/api/dialogue/stop",methods=["POST"])
def api_stop_dialogue():
    global engine
    if engine is not None:
        engine.stop()
    return jsonify({"ok":True,"message":"已请求停止"})

@app.route("/api/dialogue/export")
def api_export_dialogue():
    global engine
    if engine is None:
        return jsonify({"ok":False,"message":"无活跃会话"}),404
    fmt=request.args.get("format","markdown")
    content=engine.export_dialogue(format_type=fmt)
    ep=os.path.join(os.path.dirname(__file__),"exports"); os.makedirs(ep,exist_ok=True)
    fn=f"dialogue_{engine.session_id}.{'md' if fmt=='markdown' else 'json'}"
    fp=os.path.join(ep,fn); open(fp,"w",encoding="utf-8").write(content)
    return jsonify({"ok":True,"filename":fn,"content":content})


# ═════════ 启动入口 ════════

if __name__ == "__main__":
    print("="*60); print("  多角色扮演交互式对话系统 v2.0 (异步加速版)")
    active=Config.get_active_backend(); c=LLMClient()
    print(f"\n  LLM后端: {c.backend_name}")
    print(f"  ✅ 异步流式输出 | 连接池复用 | 上下文压缩")
    print(f"  {'✅ 后端就绪' if active!='none' else '⚠️ 未配置API Key'}")
    print(f"\n  默认角色: {role_manager.count}个 | 地址: http://{Config.HOST}:{Config.PORT}")
    print("="*60)
    app.run(host=Config.HOST,port=Config.PORT,debug=Config.DEBUG, threaded=True)
