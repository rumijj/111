import json
import os
import re
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import requests


class DeepSeekAPI:
    """DeepSeek大模型API封装，负责智能分层、Cypher生成、问答"""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.base_url = "https://api.deepseek.com/v1/chat/completions"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        # 网络稳定性参数（解决超时问题）
        self.api_timeout_seconds = 90
        self.api_max_retries = 4
        self.retry_sleep_seconds = 2

    def _call_api(self, messages: List[Dict], temperature: float = 0.1, max_tokens: int = 4000) -> Optional[str]:
        """调用DeepSeek API，带重试与退避"""
        payload = {
            "model": "deepseek-chat",
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        last_error = None
        for attempt in range(1, self.api_max_retries + 1):
            try:
                response = requests.post(
                    self.base_url,
                    headers=self.headers,
                    data=json.dumps(payload),
                    timeout=self.api_timeout_seconds,
                )
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
            except Exception as e:
                last_error = e
                print(f"DeepSeek API调用失败(第{attempt}/{self.api_max_retries}次): {str(e)}")
                if attempt < self.api_max_retries:
                    time.sleep(self.retry_sleep_seconds * attempt)

        print(f"DeepSeek API最终失败: {str(last_error)}")
        return None

    @staticmethod
    def _extract_json_block(response_text: str) -> str:
        """尽可能从模型输出中提取JSON主体，容忍代码块不完整场景"""
        text = (response_text or "").strip()
        if not text:
            return ""

        # 标准代码块
        if "```json" in text:
            part = text.split("```json", 1)[1]
            if "```" in part:
                return part.split("```", 1)[0].strip()
            return part.strip()
        if "```" in text:
            part = text.split("```", 1)[1]
            if "```" in part:
                return part.split("```", 1)[0].strip()
            text = part.strip()

        # 非代码块：截取首尾JSON数组
        left = text.find("[")
        right = text.rfind("]")
        if left != -1 and right != -1 and right > left:
            return text[left:right + 1].strip()

        return text

    @staticmethod
    def _normalize_level(level_raw: str, depth: int) -> str:
        if level_raw:
            match = re.search(r"([一二三四五六七八九十]|\d+)", str(level_raw))
            if match:
                token = match.group(1)
                mapping = {
                    "一": 1,
                    "二": 2,
                    "三": 3,
                    "四": 4,
                    "五": 5,
                    "六": 6,
                    "七": 7,
                    "八": 8,
                    "九": 9,
                    "十": 10,
                }
                idx = int(token) if token.isdigit() else mapping.get(token, depth)
                return f"{idx}级知识点"
        return f"{depth}级知识点"

    @staticmethod
    def _sanitize_text(text: str) -> str:
        if not text:
            return ""
        text = text.replace("\u3000", " ")
        text = re.sub(r"[\t\r]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _split_text_for_extraction(self, content: str, max_chars: int = 3200) -> List[str]:
        """切片：控制单片大小，提升抽取稳定性与节点覆盖数"""
        content = self._sanitize_text(content)
        if len(content) <= max_chars:
            return [content]

        blocks = re.split(r"\n\s*\n", content)
        chunks: List[str] = []
        current: List[str] = []
        current_len = 0

        for block in blocks:
            b = block.strip()
            if not b:
                continue

            if len(b) > max_chars:
                for i in range(0, len(b), max_chars):
                    sub = b[i : i + max_chars]
                    if current:
                        chunks.append("\n\n".join(current))
                        current = []
                        current_len = 0
                    chunks.append(sub)
                continue

            if current and current_len + len(b) + 2 > max_chars:
                chunks.append("\n\n".join(current))
                current = [b]
                current_len = len(b)
            else:
                current.append(b)
                current_len += len(b) + 2

        if current:
            chunks.append("\n\n".join(current))

        return chunks if chunks else [content]

    def save_chunks_to_file(self, subject: str, content: str, output_dir: str = "static/debug") -> Tuple[List[str], str]:
        """将切片结果落盘，便于你直接查看"""
        os.makedirs(output_dir, exist_ok=True)
        chunks = self._split_text_for_extraction(content)
        safe_subject = re.sub(r"[^\w\u4e00-\u9fa5-]+", "_", subject)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(output_dir, f"{safe_subject}_chunks_{ts}.json")

        payload = {
            "subject": subject,
            "chunk_count": len(chunks),
            "chunk_size_chars": [len(c) for c in chunks],
            "chunks": [{"index": i + 1, "text": c} for i, c in enumerate(chunks)],
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return chunks, file_path

    def _normalize_structured_data(self, subject: str, structured_data: List[Dict]) -> List[Dict]:
        normalized: List[Dict] = []
        seen = set()

        for item in structured_data or []:
            content = (item.get("content") or item.get("name") or "").strip()
            if not content:
                continue

            full_path = (item.get("full_path") or "").strip()
            if not full_path:
                full_path = f"{subject} > {content}"

            full_path = full_path.replace("→", ">").replace("/", ">")
            parts = [p.strip() for p in full_path.split(">") if p.strip()]
            if not parts:
                continue
            if parts[0] != subject:
                parts = [subject] + parts
            if parts[-1] != content:
                parts.append(content)

            depth = max(1, len(parts) - 1)
            level = self._normalize_level(str(item.get("level", "")), depth)
            parent = (item.get("parent") or "").strip()
            if not parent:
                parent = subject if depth == 1 else parts[-2]

            canonical_path = " > ".join(parts)
            dedupe_key = (subject, canonical_path)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)

            normalized.append(
                {
                    "subject": subject,
                    "level": level,
                    "content": content,
                    "full_path": canonical_path,
                    "parent": parent,
                    "description": (item.get("description") or "").strip(),
                }
            )

        # 1) 先按路径深度排序，确保父节点优先
        normalized.sort(key=lambda x: (x["full_path"].count(">"), x["full_path"]))

        # 2) 修复“属性类孤立节点”归属（如：时间性能/优缺点/基本操作）
        anchor_keywords = ["时间性能", "性能", "复杂度", "优缺点", "优点", "缺点", "基本操作", "操作", "实现", "应用"]
        existing_paths = {n["full_path"] for n in normalized}
        existing_names = [n["content"] for n in normalized]

        # 找潜在主体：优先“链表/树/图/数组/队列/栈/算法/模型”等名词节点
        subject_like_nodes = []
        for n in normalized:
            name = n["content"]
            if any(k in name for k in ["链表", "树", "图", "数组", "队列", "栈", "算法", "模型", "函数", "结构"]):
                subject_like_nodes.append(n)

        def find_nearest_subject_node(curr_item):
            curr_depth = curr_item["full_path"].count(">")
            candidates = [c for c in subject_like_nodes if c["full_path"] != curr_item["full_path"] and c["full_path"].count(">") <= curr_depth]
            if not candidates:
                return None
            candidates.sort(key=lambda c: (abs(curr_depth - c["full_path"].count(">")), -c["full_path"].count(">")))
            return candidates[0]

        repaired = []
        for n in normalized:
            name = n["content"]
            if any(k in name for k in anchor_keywords):
                parts = [p.strip() for p in n["full_path"].split(">") if p.strip()]
                # 若属性节点直接挂在学科下，强制下挂到最近主体
                if len(parts) == 2:
                    anchor = find_nearest_subject_node(n)
                    if anchor:
                        new_path = f"{anchor['full_path']} > {name}"
                        n["full_path"] = new_path
                        n["parent"] = anchor["content"]
                        depth = max(1, len([p for p in new_path.split(">") if p.strip()]) - 1)
                        n["level"] = self._normalize_level(n.get("level", ""), depth)
            repaired.append(n)

        # 3) 全量保证：每个节点都必须有可追溯父链（防孤立）
        repaired.sort(key=lambda x: (x["full_path"].count(">"), x["full_path"]))
        path_set = set()
        final_nodes = []
        final_seen = set()
        for n in repaired:
            parts = [p.strip() for p in n["full_path"].split(">") if p.strip()]
            if not parts or parts[0] != subject:
                parts = [subject] + parts
                n["full_path"] = " > ".join(parts)

            if len(parts) == 2:
                n["parent"] = subject
            else:
                parent_path = " > ".join(parts[:-1])
                if parent_path not in path_set:
                    # 若父路径不存在，则兜底挂到学科，杜绝孤立
                    n["full_path"] = f"{subject} > {n['content']}"
                    n["parent"] = subject
                    parts = [subject, n["content"]]

            depth = max(1, len(parts) - 1)
            n["level"] = self._normalize_level(n.get("level", ""), depth)

            key = (n["subject"], n["full_path"])
            if key in final_seen:
                continue
            final_seen.add(key)
            path_set.add(n["full_path"])
            final_nodes.append(n)

        return final_nodes

    def _extract_from_single_chunk(self, subject: str, chunk: str, chunk_index: int, chunk_total: int) -> List[Dict]:
        prompt = f"""
你是“跨学科知识图谱抽取引擎”，当前学科：{subject}。

目标：从本片段中尽可能完整抽取知识点树，要求支持综合学科，不偏向单一科目。

节点产出要求（重要）：
1) 充分覆盖：只要是明确知识单元都应抽取，禁止只抽少量主标题。
2) 对较长片段，目标抽取数量尽量>=20个节点；若信息密度高可更多。
3) 全文最终会合并，目标总节点数达到“数百级别”（取决于原文长度）。

抽取规则：
- 仅保留可教学知识：概念、原理、定理、方法、步骤、结构、机制、模型、公式、术语体系、史地知识点等；
- 过滤无效文本：口号、致谢、页码、题号、空泛语句；
- 层级使用1~6级；父子关系必须语义正确；
- 字段必须完整：subject, level, content, full_path, parent, description；
- full_path必须以“{subject} > ...”开头；
- 一级节点parent必须为“{subject}”；
- 绝对禁止“孤立节点”：每个节点必须可沿父链追溯到{subject}；
- 类似“时间性能/优缺点/基本操作”这类属性节点，必须挂到对应主体（如“单链表”）下；
- 输出仅JSON数组，不得输出任何其他文本。

片段进度：{chunk_index}/{chunk_total}
文档片段：
{chunk}
"""

        messages = [
            {"role": "system", "content": "你是专业跨学科知识抽取专家，只返回JSON数组。"},
            {"role": "user", "content": prompt},
        ]

        response = self._call_api(messages, temperature=0.0, max_tokens=4000)
        if not response:
            return []

        extracted = self._extract_json_block(response)
        try:
            data = json.loads(extracted)
            return data if isinstance(data, list) else []
        except Exception:
            # 二次修复：去掉常见尾逗号再试
            try:
                repaired = re.sub(r",\s*([\]}])", r"\1", extracted)
                data = json.loads(repaired)
                return data if isinstance(data, list) else []
            except Exception:
                print(f"分片{chunk_index}格式已自动校准（第1轮）")

        # 兜底：让模型只做JSON修复，不做语义改写
        repair_prompt = f"""
将下面内容修复为合法JSON数组，不要增删语义，只修复格式问题。
如果没有足够内容可修复，返回空数组[]。
只输出JSON数组，不要解释：
{response}
"""
        repair_messages = [
            {"role": "system", "content": "你是JSON修复器，只输出合法JSON数组。"},
            {"role": "user", "content": repair_prompt},
        ]
        repaired_response = self._call_api(repair_messages, temperature=0.0, max_tokens=4000)
        if not repaired_response:
            return []

        try:
            repaired_text = self._extract_json_block(repaired_response)
            data = json.loads(repaired_text)
            return data if isinstance(data, list) else []
        except Exception:
            print(f"分片{chunk_index}格式校准未通过，已略过该分片")
            return []

    def _consolidate_hierarchy(self, subject: str, normalized_data: List[Dict]) -> List[Dict]:
        if not normalized_data:
            return []

        raw_json = json.dumps(normalized_data, ensure_ascii=False)
        prompt = f"""
你将收到跨分片抽取结果，请做全局层级治理：
1) 合并重复/近义节点，保留信息更完整者；
2) 校正错误父子关系；
3) 保留跨学科完整覆盖，不要过度删减节点；
4) level与full_path深度严格一致；
5) 输出仍是JSON数组。

硬性约束：
- subject固定为"{subject}"；
- 一级节点parent固定为"{subject}"；
- 仅输出JSON数组。

输入：
{raw_json}
"""

        messages = [
            {"role": "system", "content": "你是知识图谱层级治理专家，只输出JSON数组。"},
            {"role": "user", "content": prompt},
        ]

        response = self._call_api(messages, temperature=0.0, max_tokens=4000)
        if not response:
            return normalized_data

        try:
            consolidated = json.loads(self._extract_json_block(response))
            if isinstance(consolidated, list) and consolidated:
                return self._normalize_structured_data(subject, consolidated)
            return normalized_data
        except Exception:
            print("全局层级校准已跳过，沿用本地规范化结果")
            return normalized_data

    def save_extraction_result(self, subject: str, structured_data: List[Dict], output_dir: str = "static/debug") -> str:
        os.makedirs(output_dir, exist_ok=True)
        safe_subject = re.sub(r"[^\w\u4e00-\u9fa5-]+", "_", subject)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(output_dir, f"{safe_subject}_extracted_{ts}.json")
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(structured_data, f, ensure_ascii=False, indent=2)
        return file_path

    def parse_and_hierarchize(self, subject: str, content: str, pre_chunks: Optional[List[str]] = None) -> Optional[List[Dict]]:
        content = self._sanitize_text(content)
        if not content:
            return None

        chunks = pre_chunks if pre_chunks else self._split_text_for_extraction(content, max_chars=3200)
        all_items: List[Dict] = []

        for idx, chunk in enumerate(chunks, start=1):
            chunk_items = self._extract_from_single_chunk(subject, chunk, idx, len(chunks))
            if chunk_items:
                all_items.extend(chunk_items)

        if not all_items:
            return None

        normalized = self._normalize_structured_data(subject, all_items)
        if not normalized:
            return None

        consolidated = self._consolidate_hierarchy(subject, normalized)
        return consolidated if consolidated else normalized

    @staticmethod
    def _escape_cypher(text: str) -> str:
        if not text:
            return ""
        return text.replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ").replace("\r", " ")

    def _compute_parent_path(self, full_path: str, subject: str) -> Tuple[str, bool]:
        parts = [p.strip() for p in (full_path or "").split(">") if p.strip()]
        if len(parts) <= 1:
            return "", True
        if len(parts) == 2:
            return subject, True
        return " > ".join(parts[:-1]), False

    def generate_cypher(self, structured_data: List[Dict]) -> Optional[List[str]]:
        if not structured_data:
            return None

        subject = structured_data[0].get("subject", "").strip()
        if not subject:
            return None

        cypher_lines: List[str] = []
        subject_escaped = self._escape_cypher(subject)
        cypher_lines.append(f"MERGE (s:Subject {{name: '{subject_escaped}'}}) SET s.type = '学科'")

        parent_children: Dict[str, List[str]] = {}

        for item in structured_data:
            name = self._escape_cypher(item.get("content", "").strip())
            level = self._escape_cypher(item.get("level", "").strip())
            full_path_raw = item.get("full_path", "").strip()
            full_path = self._escape_cypher(full_path_raw)
            description = self._escape_cypher((item.get("description") or "").strip())

            if not name or not full_path:
                continue

            cypher_lines.append(
                "MERGE (k:Knowledge {full_path: '"
                + full_path
                + "', subject: '"
                + subject_escaped
                + "'}) "
                "SET k.name = '"
                + name
                + "', k.level = '"
                + level
                + "', k.description = '"
                + description
                + "'"
            )

            parent_path_raw, is_subject_parent = self._compute_parent_path(full_path_raw, subject)
            if is_subject_parent:
                cypher_lines.append(
                    "MATCH (s:Subject {name: '"
                    + subject_escaped
                    + "'}), "
                    "(k:Knowledge {full_path: '"
                    + full_path
                    + "', subject: '"
                    + subject_escaped
                    + "'}) "
                    "MERGE (s)-[:HAS_KNOWLEDGE]->(k)"
                )
            else:
                parent_path = self._escape_cypher(parent_path_raw)
                cypher_lines.append(
                    "MATCH (p:Knowledge {full_path: '"
                    + parent_path
                    + "', subject: '"
                    + subject_escaped
                    + "'}), "
                    "(k:Knowledge {full_path: '"
                    + full_path
                    + "', subject: '"
                    + subject_escaped
                    + "'}) "
                    "MERGE (p)-[:HAS_CHILD]->(k)"
                )

                if parent_path_raw not in parent_children:
                    parent_children[parent_path_raw] = []
                parent_children[parent_path_raw].append(full_path_raw)

        # 兄弟节点间建立RELATED_TO关系，增强知识点间横向关联
        for _, children in parent_children.items():
            unique_children = list(dict.fromkeys([c for c in children if c]))
            for i in range(len(unique_children)):
                for j in range(i + 1, len(unique_children)):
                    c1 = self._escape_cypher(unique_children[i])
                    c2 = self._escape_cypher(unique_children[j])
                    cypher_lines.append(
                        "MATCH (a:Knowledge {full_path: '"
                        + c1
                        + "', subject: '"
                        + subject_escaped
                        + "'}), "
                        "(b:Knowledge {full_path: '"
                        + c2
                        + "', subject: '"
                        + subject_escaped
                        + "'}) "
                        "MERGE (a)-[:RELATED_TO]->(b)"
                    )

        return cypher_lines

    def validate_cypher(self, cypher_statements: List[str]) -> List[str]:
        if not cypher_statements:
            return []

        forbidden = ["DROP", "DELETE ALL", "ALTER", "CREATE USER", "GRANT", "REMOVE ALL"]
        valid_lines = []
        for line in cypher_statements:
            stmt = (line or "").strip()
            if not stmt:
                continue
            upper_stmt = stmt.upper()
            if any(keyword in upper_stmt for keyword in forbidden):
                continue
            if not upper_stmt.startswith(("MERGE", "MATCH", "CREATE", "SET")):
                continue
            valid_lines.append(stmt)
        return valid_lines

    def answer_question(self, subject: str, question: str, neo4j_data: str) -> Optional[str]:
        prompt = f"""
你需要基于以下信息回答用户关于「{subject}」的问题：
1. 知识点数据：
{neo4j_data}
2. 回答要求：
- 基于提供的知识点数据，不要编造信息
- 语言通俗易懂，逻辑清晰
- 分点说明（如果需要）

用户问题：{question}
"""

        messages = [
            {"role": "system", "content": "你是专业的学科知识问答专家，能基于给定知识点精准回答。"},
            {"role": "user", "content": prompt},
        ]

        return self._call_api(messages, temperature=0.2, max_tokens=1200)


if __name__ == "__main__":
    api = DeepSeekAPI()
    test_content = """
数学中的函数包括一次函数和二次函数，一次函数形式为y=kx+b（k≠0），
二次函数一般形式为y=ax²+bx+c。几何中三角形分为锐角、直角、钝角三角形。
"""
    chunks, chunks_file = api.save_chunks_to_file("数学", test_content)
    print("切片文件:", chunks_file)
    hierarchy = api.parse_and_hierarchize("数学", test_content, pre_chunks=chunks)
    print("节点数:", len(hierarchy or []))
