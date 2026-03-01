from flask import Flask, render_template_string, request, jsonify, Response
from neo4j_connector import Neo4jConnector
from data_parser import UniversalDataParser
from deepseek_api import DeepSeekAPI
from pyvis.network import Network
import os
import uuid

# 初始化Flask应用
app = Flask(__name__)

# 初始化核心组件
neo4j_connector = Neo4jConnector()
neo4j_connector.connect()
deepseek_api = DeepSeekAPI(api_key="你的apikey")
data_parser = UniversalDataParser()

# 创建必要文件夹
os.makedirs("static/graphs", exist_ok=True)
os.makedirs("static/debug", exist_ok=True)
os.makedirs("uploads", exist_ok=True)
os.makedirs("templates", exist_ok=True)


def generate_frontend():
    """生成交互式前端页面"""
    html = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>多学科知识图谱系统</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: "Microsoft YaHei", Arial, sans-serif;
            background: linear-gradient(135deg, #eef4ff 0%, #f8fbff 45%, #f6fffc 100%);
            padding: 20px;
            color: #1f2d3d;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .header {
            text-align: center;
            margin-bottom: 28px;
            color: #123a63;
            padding: 28px 20px;
            border-radius: 18px;
            background: rgba(255,255,255,0.85);
            box-shadow: 0 8px 30px rgba(41, 98, 255, 0.12);
        }
        .header h1 { font-size: 34px; letter-spacing: 1px; margin-bottom: 8px; }
        .card {
            background: rgba(255,255,255,0.92);
            border-radius: 16px;
            box-shadow: 0 8px 24px rgba(15, 42, 79, 0.10);
            border: 1px solid #e8effc;
            padding: 22px;
            margin-bottom: 20px;
        }
        .card-title {
            color: #2f6fed;
            margin-bottom: 16px;
            padding-bottom: 10px;
            border-bottom: 1px solid #e9eef7;
            font-size: 22px;
        }
        .form-group { margin-bottom: 15px; }
        label { display: block; margin-bottom: 6px; color: #2a3d53; font-weight: 600; }
        input, select, textarea {
            width: 100%;
            padding: 11px 12px;
            border: 1px solid #d5e1f7;
            border-radius: 10px;
            font-size: 14px;
            background: #fcfdff;
        }
        input:focus, select:focus, textarea:focus {
            outline: none;
            border-color: #4c8dff;
            box-shadow: 0 0 0 3px rgba(76,141,255,0.18);
        }
        button {
            background: linear-gradient(135deg, #3f88ff 0%, #2563eb 100%);
            color: white;
            border: none;
            padding: 10px 22px;
            border-radius: 10px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            box-shadow: 0 6px 18px rgba(37, 99, 235, 0.25);
        }
        button:hover { transform: translateY(-1px); filter: brightness(1.03); }
        .graph-container {
            height: 760px;
            width: 100%;
            border-radius: 14px;
            overflow: hidden;
            border: 1px solid #e1e8f8;
            background: #f9fbff;
        }
        #answer, #uploadResult {
            margin-top: 10px;
            padding: 14px;
            background-color: #f8fbff;
            border-radius: 10px;
            min-height: 44px;
            border: 1px solid #e5ecfb;
        }
        .loading { display: none; color: #2f6fed; margin-left: 10px; font-weight: 600; }
        .success { color: #1f9d63; }
        .error { color: #e05252; }
        iframe { width: 100%; height: 100%; border: none; }
        .mono { font-family: Consolas, monospace; font-size: 12px; color: #55657a; margin-top: 5px; }
        .mono a { color: #2f6fed; text-decoration: none; }
        .mono a:hover { text-decoration: underline; }
        .progress-wrap { margin-top: 12px; display: none; }
        .progress-track { height: 10px; background: #e7efff; border-radius: 999px; overflow: hidden; }
        .progress-fill { height: 100%; width: 0%; background: linear-gradient(90deg, #38bdf8, #2563eb); transition: width .28s ease; }
        .progress-text { margin-top: 6px; font-size: 12px; color: #3f5572; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>多学科知识图谱系统</h1>
            <p>基于DeepSeek的切片抽取与Neo4j图谱构建</p>
        </div>

        <div class="card">
            <h2 class="card-title">1. 上传学科资料</h2>
            <div class="form-group">
                <label for="subjectName">学科名称</label>
                <input type="text" id="subjectName" placeholder="请输入学科名称（如：数学、物理、历史）" required>
            </div>
            <div class="form-group">
                <label for="fileUpload">选择资料文件（支持.docx/.txt）</label>
                <input type="file" id="fileUpload" accept=".docx,.txt" required>
            </div>
            <button onclick="uploadFile()">上传并智能解析</button>
            <span class="loading" id="uploadLoading">处理中，请稍候...</span>
            <div id="uploadResult"></div>
        </div>

        <div class="card">
            <h2 class="card-title">2. 生成知识图谱</h2>
            <div class="form-group">
                <label for="subjectSelect">选择学科</label>
                <select id="subjectSelect">
                    <option value="">请选择学科</option>
                </select>
            </div>
            <button onclick="generateGraph()">生成交互式图谱</button>
            <span class="loading" id="graphLoading">生成中，请稍候...</span>
            <div class="progress-wrap" id="graphProgressWrap">
                <div class="progress-track"><div class="progress-fill" id="graphProgressFill"></div></div>
                <div class="progress-text" id="graphProgressText">准备开始...</div>
            </div>
            <div class="graph-container" id="graphContainer">
                <div style="display:flex;align-items:center;justify-content:center;height:100%;color:#999;">请先上传学科资料并生成图谱</div>
            </div>
        </div>

        <div class="card">
            <h2 class="card-title">3. 知识问答</h2>
            <div class="form-group">
                <label for="questionInput">输入你的问题</label>
                <textarea id="questionInput" rows="3" placeholder="例如：这个学科的核心知识主干有哪些？"></textarea>
            </div>
            <button onclick="askQuestion()">提交问题</button>
            <span class="loading" id="questionLoading">思考中，请稍候...</span>
            <div id="answer"></div>
        </div>
    </div>

    <script>
        window.onload = function() { loadSubjects(); };

        async function loadSubjects() {
            try {
                const response = await fetch('/get_subjects');
                const result = await response.json();
                const select = document.getElementById('subjectSelect');
                select.innerHTML = '<option value="">请选择学科</option>';
                (result.subjects || []).forEach(subject => {
                    const option = document.createElement('option');
                    option.value = subject;
                    option.textContent = subject;
                    select.appendChild(option);
                });
            } catch (e) {
                console.error('加载学科列表失败:', e);
            }
        }

        async function uploadFile() {
            const subject = document.getElementById('subjectName').value.trim();
            const file = document.getElementById('fileUpload').files[0];
            const loading = document.getElementById('uploadLoading');
            const result = document.getElementById('uploadResult');

            if (!subject || !file) {
                result.innerHTML = '<span class="error">请填写学科名称并选择文件</span>';
                return;
            }

            loading.style.display = 'inline';
            result.innerHTML = '';

            const formData = new FormData();
            formData.append('subject', subject);
            formData.append('file', file);

            try {
                const response = await fetch('/upload', { method: 'POST', body: formData });
                const data = await response.json();
                if (data.status === 'success') {
                    result.innerHTML = `
                        <div class="success">${data.message}</div>
                        <div class="mono">切片文件：${data.chunk_file ? `<a href="/${data.chunk_file}" target="_blank">${data.chunk_file}</a>` : '-'}</div>
                        <div class="mono">抽取文件：${data.extracted_file ? `<a href="/${data.extracted_file}" target="_blank">${data.extracted_file}</a>` : '-'}</div>
                        <div class="mono">Cypher文件：${data.cypher_file ? `<a href="/${data.cypher_file}" target="_blank">${data.cypher_file}</a>` : '-'}</div>
                    `;
                    loadSubjects();
                } else {
                    result.innerHTML = `
                        <div class="error">${data.message}</div>
                        <div class="mono">切片文件：${data.chunk_file ? `<a href="/${data.chunk_file}" target="_blank">${data.chunk_file}</a>` : '-'}</div>
                        <div class="mono">抽取文件：${data.extracted_file ? `<a href="/${data.extracted_file}" target="_blank">${data.extracted_file}</a>` : '-'}</div>
                        <div class="mono">Cypher文件：${data.cypher_file ? `<a href="/${data.cypher_file}" target="_blank">${data.cypher_file}</a>` : '-'}</div>
                    `;
                }
            } catch (e) {
                result.innerHTML = `<span class="error">上传失败：${e.message}</span>`;
            } finally {
                loading.style.display = 'none';
            }
        }

        async function generateGraph() {
            const subject = document.getElementById('subjectSelect').value;
            const loading = document.getElementById('graphLoading');
            const container = document.getElementById('graphContainer');
            const progressWrap = document.getElementById('graphProgressWrap');
            const progressFill = document.getElementById('graphProgressFill');
            const progressText = document.getElementById('graphProgressText');

            if (!subject) {
                alert('请选择学科');
                return;
            }

            loading.style.display = 'inline';
            progressWrap.style.display = 'block';
            progressFill.style.width = '8%';
            progressText.textContent = '开始请求图谱数据...';
            container.innerHTML = '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#999;">生成中，请稍候...</div>';

            try {
                progressFill.style.width = '35%';
                progressText.textContent = '正在查询知识节点与关系...';

                const response = await fetch(`/generate_graph?subject=${encodeURIComponent(subject)}`);

                progressFill.style.width = '72%';
                progressText.textContent = '正在渲染图谱页面...';

                const data = await response.json();
                if (data.status === 'success') {
                    progressFill.style.width = '92%';
                    container.innerHTML = `<iframe src="${data.graph_url}"></iframe>`;
                    progressText.textContent = '图谱生成成功，正在加载显示...';
                    setTimeout(() => {
                        progressFill.style.width = '100%';
                        progressText.textContent = '完成';
                    }, 220);
                } else {
                    container.innerHTML = `<span class="error">${data.message}</span>`;
                    progressText.textContent = `生成失败：${data.message}`;
                }
            } catch (e) {
                container.innerHTML = `<span class="error">生成失败：${e.message}</span>`;
                progressText.textContent = `生成失败：${e.message}`;
            } finally {
                loading.style.display = 'none';
                setTimeout(() => {
                    progressWrap.style.display = 'none';
                    progressFill.style.width = '0%';
                    progressText.textContent = '准备开始...';
                }, 900);
            }
        }

        async function askQuestion() {
            const subject = document.getElementById('subjectSelect').value;
            const question = document.getElementById('questionInput').value;
            const loading = document.getElementById('questionLoading');
            const answer = document.getElementById('answer');

            if (!subject || !question) {
                alert('请选择学科并输入问题');
                return;
            }

            loading.style.display = 'inline';
            answer.innerHTML = '';

            try {
                const response = await fetch('/ask_question', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ subject, question })
                });
                const data = await response.json();
                answer.textContent = data.answer || '暂无相关回答';
            } catch (e) {
                answer.innerHTML = `<span class="error">回答失败：${e.message}</span>`;
            } finally {
                loading.style.display = 'none';
            }
        }
    </script>
</body>
</html>
    """
    with open("templates/index.html", "w", encoding="utf-8") as f:
        f.write(html)


@app.route('/')
def index():
    generate_frontend()
    return render_template_string(open("templates/index.html", "r", encoding="utf-8").read())


@app.route('/get_subjects')
def get_subjects():
    subjects = neo4j_connector.get_all_subjects()
    return jsonify({"status": "success", "subjects": subjects})


@app.route('/upload', methods=['POST'])
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({"status": "error", "message": "未上传文件"})

        file = request.files['file']
        subject = request.form.get('subject', '').strip()

        if file.filename == '' or not subject:
            return jsonify({"status": "error", "message": "文件名或学科名称不能为空"})

        file_id = str(uuid.uuid4())
        file_path = f"uploads/{file_id}_{file.filename}"
        file.save(file_path)

        content = data_parser.parse_file(file_path)
        if not content:
            return jsonify({"status": "error", "message": "文件解析失败"})

        # 先切片并落盘，再按切片抽取
        chunks, chunk_file_path = deepseek_api.save_chunks_to_file(subject, content)

        structured_data = deepseek_api.parse_and_hierarchize(subject, content, pre_chunks=chunks)
        if not structured_data:
            return jsonify({
                "status": "error",
                "message": "智能分层失败（可能是API超时或文档有效内容不足）",
                "chunk_file": chunk_file_path,
            })

        extracted_file_path = deepseek_api.save_extraction_result(subject, structured_data)

        cypher_list = deepseek_api.generate_cypher(structured_data)
        if not cypher_list:
            return jsonify({
                "status": "error",
                "message": "Cypher生成失败",
                "chunk_file": chunk_file_path,
                "extracted_file": extracted_file_path,
            })

        valid_cypher = deepseek_api.validate_cypher(cypher_list)
        if not valid_cypher:
            return jsonify({
                "status": "error",
                "message": "Cypher校验失败",
                "chunk_file": chunk_file_path,
                "extracted_file": extracted_file_path,
            })

        cypher_file_path = extracted_file_path.replace("_extracted_", "_cypher_").replace(".json", ".txt")
        with open(cypher_file_path, "w", encoding="utf-8") as f:
            f.write("\n".join(valid_cypher))

        success = neo4j_connector.execute_cypher_batch(valid_cypher)
        if not success:
            return jsonify({
                "status": "error",
                "message": "Neo4j数据写入失败",
                "chunk_file": chunk_file_path,
                "extracted_file": extracted_file_path,
                "cypher_file": cypher_file_path,
            })

        return jsonify({
            "status": "success",
            "message": f"✅ 成功处理{subject}资料：切片{len(chunks)}段，节点{len(structured_data)}个，Cypher {len(valid_cypher)}条",
            "chunk_file": chunk_file_path,
            "extracted_file": extracted_file_path,
            "cypher_file": cypher_file_path,
            "chunk_count": len(chunks),
            "node_count": len(structured_data),
            "cypher_count": len(valid_cypher),
        })

    except Exception as e:
        return jsonify({"status": "error", "message": f"处理失败：{str(e)}"})


@app.route('/generate_graph')
def generate_graph():
    try:
        subject = request.args.get('subject', '').strip()
        if not subject:
            return jsonify({"status": "error", "message": "学科名称不能为空"})

        node_cypher = f"""
        MATCH (s:Subject {{name: '{subject}'}})
        OPTIONAL MATCH (k:Knowledge {{subject: '{subject}'}})
        RETURN s, collect(DISTINCT k) as ks
        """
        rel_cypher = f"""
        MATCH (p:Knowledge {{subject: '{subject}'}})-[r:HAS_CHILD|RELATED_TO]->(c:Knowledge {{subject: '{subject}'}})
        RETURN DISTINCT p.full_path AS parent_path, c.full_path AS child_path, type(r) AS rel_type
        """
        root_rel_cypher = f"""
        MATCH (s:Subject {{name: '{subject}'}})-[:HAS_KNOWLEDGE]->(k:Knowledge {{subject: '{subject}'}})
        RETURN DISTINCT k.full_path AS root_path
        """

        node_results = neo4j_connector.query(node_cypher)
        rel_results = neo4j_connector.query(rel_cypher)
        root_rel_results = neo4j_connector.query(root_rel_cypher)

        if not node_results:
            return jsonify({"status": "error", "message": f"未找到{subject}的知识点数据"})

        subject_node = node_results[0].get('s')
        knowledge_nodes = node_results[0].get('ks', [])
        if not subject_node or not knowledge_nodes:
            return jsonify({"status": "error", "message": f"未找到{subject}的知识点数据"})

        net = Network(
            height="760px",
            width="100%",
            directed=True,
            bgcolor="#f8fbff",
            font_color="#1f2d3d",
            cdn_resources='remote'
        )
        net.barnes_hut(gravity=-25000, central_gravity=0.25, spring_length=170, spring_strength=0.04, damping=0.09)
        net.set_options("""
        {
          "nodes": {
            "shape": "dot",
            "borderWidth": 2,
            "borderWidthSelected": 3,
            "font": { "size": 26, "face": "Microsoft YaHei", "color": "#102a43", "strokeWidth": 0 },
            "scaling": { "min": 26, "max": 66, "label": { "enabled": true, "min": 20, "max": 34 } },
            "labelHighlightBold": false
          },
          "edges": {
            "smooth": { "enabled": true, "type": "dynamic" },
            "width": 2,
            "font": { "size": 14, "align": "middle", "color": "#3b4a5a" }
          },
          "interaction": {
            "hover": true,
            "tooltipDelay": 120,
            "navigationButtons": true,
            "keyboard": true,
            "zoomView": true
          },
          "physics": {
            "stabilization": true,
            "barnesHut": {
              "gravitationalConstant": -22000,
              "springConstant": 0.03,
              "springLength": 170
            }
          }
        }
        """)

        subject_id = f"subject::{subject}"
        net.add_node(subject_id, label=subject, size=70, color={"background": "#2f6fed", "border": "#1e4fb8", "highlight": {"background": "#4f8cff", "border": "#1e4fb8"}}, shape="dot", title=f"学科：{subject}", font={"size": 28, "color": "#0b1f33"})

        node_ids = {}
        for k in knowledge_nodes:
            if not k:
                continue
            full_path = k.get('full_path')
            if not full_path:
                continue
            node_id = f"k::{full_path}"
            node_ids[full_path] = node_id

            level_text = (k.get('level') or '').strip()
            level_match = ''.join([ch for ch in level_text if ch.isdigit()])
            depth_by_level = int(level_match) if level_match else max(1, len([p for p in full_path.split('>') if p.strip()]) - 1)
            # 三层主色：1级/2级/3级；更深层统一归入3级色系，避免看起来单调
            depth = 3 if depth_by_level >= 3 else max(1, depth_by_level)
            size_map = {1: 62, 2: 54, 3: 46}
            size = size_map.get(depth, 46)
            color_map = {
                1: {"background": "#22c55e", "border": "#15803d"},
                2: {"background": "#f59e0b", "border": "#b45309"},
                3: {"background": "#8b5cf6", "border": "#6d28d9"}
            }
            node_color = color_map.get(depth, {"background": "#8b5cf6", "border": "#6d28d9"})

            node_name = (k.get('name') or '').strip()
            if not node_name:
                node_name = [p.strip() for p in full_path.split('>') if p.strip()][-1]

            net.add_node(
                node_id,
                label=node_name,
                size=size,
                color={"background": node_color["background"], "border": node_color["border"], "highlight": {"background": node_color["background"], "border": "#0f172a"}},
                shape="dot",
                title=f"{k.get('level', '知识点')}：{node_name}<br/>路径：{full_path}",
                font={"size": 24, "color": "#0b1f33", "strokeWidth": 0, "vadjust": 0}
            )

        # 统一加边，避免重复并确保全连通
        edge_set = set()
        degree_map = {nid: 0 for nid in node_ids.values()}

        def add_edge_once(src, dst, label, color, width=2, dashes=False):
            key = (src, dst, label)
            if key in edge_set:
                return
            edge_set.add(key)
            net.add_edge(src, dst, label=label, color=color, width=width, dashes=dashes)
            if src in degree_map:
                degree_map[src] += 1
            if dst in degree_map:
                degree_map[dst] += 1

        # Subject -> 一级节点（优先使用Neo4j中真实HAS_KNOWLEDGE关系）
        root_paths = set()
        for row in root_rel_results:
            rp = row.get('root_path')
            if rp and rp in node_ids:
                root_paths.add(rp)
                add_edge_once(subject_id, node_ids[rp], "HAS_KNOWLEDGE", "#95a5a6", width=2)

        # 兜底：按路径补齐一级关系，防止绿色节点未连到蓝色节点
        for full_path, nid in node_ids.items():
            parts = [p.strip() for p in full_path.split('>') if p.strip()]
            if len(parts) == 2 and parts[0] == subject and full_path not in root_paths:
                add_edge_once(subject_id, nid, "HAS_KNOWLEDGE", "#95a5a6", width=2)

        # 知识点关系（HAS_CHILD + RELATED_TO）
        for rel in rel_results:
            parent_path = rel.get('parent_path')
            child_path = rel.get('child_path')
            rel_type = rel.get('rel_type', 'HAS_CHILD')
            if parent_path and child_path and parent_path in node_ids and child_path in node_ids:
                if rel_type == 'RELATED_TO':
                    add_edge_once(node_ids[parent_path], node_ids[child_path], "RELATED_TO", "#7c3aed", width=3, dashes=True)
                else:
                    add_edge_once(node_ids[parent_path], node_ids[child_path], "HAS_CHILD", "#64748b", width=2)

        # 兜底：修复孤立节点，按full_path父路径补边，保证“环环相扣”
        for full_path, nid in node_ids.items():
            if degree_map.get(nid, 0) > 0:
                continue
            parts = [p.strip() for p in full_path.split('>') if p.strip()]
            if len(parts) <= 2:
                add_edge_once(subject_id, nid, "HAS_KNOWLEDGE", "#95a5a6", width=2)
                continue
            parent_path = " > ".join(parts[:-1])
            if parent_path in node_ids:
                add_edge_once(node_ids[parent_path], nid, "HAS_CHILD", "#64748b", width=2)
            else:
                add_edge_once(subject_id, nid, "HAS_KNOWLEDGE", "#95a5a6", width=2)

        graph_path = f"static/graphs/{subject}_graph.html"
        net.save_graph(graph_path)

        return jsonify({"status": "success", "graph_url": f"/{graph_path}", "message": f"成功生成{subject}的知识图谱"})

    except Exception as e:
        return jsonify({"status": "error", "message": f"图谱生成失败：{str(e)}"})


@app.route('/ask_question', methods=['POST'])
def ask_question():
    try:
        data = request.get_json()
        subject = data.get('subject', '').strip()
        question = data.get('question', '').strip()

        if not subject or not question:
            return jsonify({"status": "error", "answer": "请提供学科名称和问题"})

        neo4j_data = neo4j_connector.query_subject_data(subject)
        answer = deepseek_api.answer_question(subject, question, neo4j_data)
        if not answer:
            answer = f"未找到关于「{subject}」的「{question}」相关信息"

        return jsonify({"status": "success", "answer": answer})

    except Exception as e:
        return jsonify({"status": "error", "answer": f"回答生成失败：{str(e)}"})


@app.route('/favicon.ico')
def favicon():
    return Response(status=204)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
