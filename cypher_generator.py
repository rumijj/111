# cypher_generator.py
import re
from neo4j import GraphDatabase, basic_auth
from typing import List, Dict


class CypherGenerator:
    """Cypher语句生成器，负责生成并校验Cypher语句"""

    def __init__(self):
        # 定义Cypher注入/幻觉检查规则
        self.forbidden_patterns = [
            r"DROP\s+DATABASE", r"DELETE\s+ALL", r"DROP\s+INDEX",
            r"ALTER\s+DATABASE", r"CREATE\s+USER", r"GRANT\s+"
        ]
        self.neo4j_config = {
            "uri": "bolt://localhost:7687",
            "user": "neo4j",
            "password": "liaoxiran310*"
        }

    def generate_cypher(self, structured_data: List[Dict]) -> List[str]:
        """
        根据分层数据生成Cypher语句
        :param structured_data: 分层后的知识点数据
        :return: Cypher语句列表
        """
        cypher_statements = []

        if not structured_data:
            return cypher_statements

        # 1. 创建主学科节点
        subject = structured_data[0]["subject"]
        cypher_statements.append(f"MERGE (s:Subject {{name: '{self.escape_string(subject)}'}}) SET s.type = '学科'")

        # 2. 创建知识点节点和关系
        for item in structured_data:
            # 生成节点Cypher
            node_name = self.escape_string(item["content"])
            level = item["level"]
            parent_name = self.escape_string(item["parent"])

            # 创建知识点节点
            cypher = f"""
            MERGE (k:Knowledge {{name: '{node_name}', level: '{level}', full_path: '{self.escape_string(item['full_path'])}'}})
            SET k.description = '{self.escape_string(item.get('description', ''))}'
            """
            cypher_statements.append(cypher.strip())

            # 创建父子关系
            if parent_name == subject:
                # 关联到主学科
                rel_cypher = f"""
                MATCH (s:Subject {{name: '{self.escape_string(subject)}'}}), (k:Knowledge {{name: '{node_name}'}})
                MERGE (s)-[:HAS_KNOWLEDGE]->(k)
                """
            else:
                # 关联到父知识点
                rel_cypher = f"""
                MATCH (p:Knowledge {{name: '{parent_name}'}}), (k:Knowledge {{name: '{node_name}'}})
                MERGE (p)-[:HAS_CHILD]->(k)
                """
            cypher_statements.append(rel_cypher.strip())

        return cypher_statements

    def escape_string(self, text: str) -> str:
        """转义Cypher中的特殊字符，避免语法错误"""
        if not text:
            return ""
        return text.replace("'", "\\'").replace('"', '\\"').replace("\n", " ").replace("\r", " ")

    def validate_cypher(self, cypher_statements: List[str]) -> List[str]:
        """
        校验Cypher语句，避免幻觉和危险操作
        :param cypher_statements: 待校验的Cypher列表
        :return: 校验通过的Cypher列表
        """
        valid_statements = []

        for stmt in cypher_statements:
            # 1. 检查危险操作
            has_forbidden = any(re.search(pattern, stmt, re.IGNORECASE) for pattern in self.forbidden_patterns)
            if has_forbidden:
                print(f"⚠️  危险Cypher语句被过滤: {stmt[:50]}...")
                continue

            # 2. 检查语法基本合法性
            if not re.match(r"^(MERGE|MATCH|SET|CREATE)", stmt, re.IGNORECASE):
                print(f"⚠️  无效Cypher语句被过滤: {stmt[:50]}...")
                continue

            valid_statements.append(stmt)

        return valid_statements

    def test_cypher(self, cypher: str) -> bool:
        """测试Cypher语句是否能正常执行"""
        try:
            driver = GraphDatabase.driver(
                self.neo4j_config["uri"],
                auth=basic_auth(self.neo4j_config["user"], self.neo4j_config["password"])
            )
            with driver.session() as session:
                # 使用只读模式测试
                session.run(f"EXPLAIN {cypher}")
            driver.close()
            return True
        except Exception as e:
            print(f"❌ Cypher测试失败: {str(e)}")
            return False


# 测试示例
if __name__ == "__main__":
    from data_parser import SubjectDataParser

    # 解析数据
    parser = SubjectDataParser()
    text = parser.parse_word_file("学科资料.docx")
    structured_data = parser.parse_hierarchically("计算机科学", text)

    # 生成并校验Cypher
    generator = CypherGenerator()
    cypher_list = generator.generate_cypher(structured_data)
    valid_cypher = generator.validate_cypher(cypher_list)

    print("生成的有效Cypher示例：")
    for cypher in valid_cypher[:3]:  # 打印前3条
        print(cypher)
        print("-" * 50)