# neo4j_connector.py
from neo4j import GraphDatabase, basic_auth
from typing import List, Dict


class Neo4jConnector:
    """Neo4j连接器，适配多学科场景"""

    def __init__(self, uri: str = "bolt://localhost:7687", user: str = "neo4j", password: str = "你的neo4j密码"):
        self.uri = uri
        self.user = user
        self.password = password
        self.driver = None

    def connect(self) -> bool:
        """连接Neo4j数据库"""
        try:
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=basic_auth(self.user, self.password)
            )
            self.driver.verify_connectivity()
            print("✅ Neo4j连接成功")
            return True
        except Exception as e:
            print(f"❌ Neo4j连接失败: {str(e)}")
            return False

    def execute_cypher_batch(self, cypher_statements: List[str]) -> bool:
        """批量执行Cypher语句"""
        if not self.driver:
            if not self.connect():
                return False

        try:
            with self.driver.session() as session:
                for stmt in cypher_statements:
                    if stmt.strip():
                        session.run(stmt)
            print(f"✅ 成功执行 {len(cypher_statements)} 条Cypher语句")
            return True
        except Exception as e:
            print(f"❌ Cypher执行失败: {str(e)}")
            return False

    def query(self, cypher: str) -> List[Dict]:
        """通用查询方法（新增！）"""
        if not self.driver:
            if not self.connect():
                return []

        try:
            with self.driver.session() as session:
                result = session.run(cypher)
                return [record.data() for record in result]
        except Exception as e:
            print(f"❌ 通用查询失败: {str(e)}")
            return []

    def query_subject_data(self, subject: str) -> str:
        """查询指定学科的所有知识点数据（用于问答）"""
        if not self.driver:
            if not self.connect():
                return ""

        cypher = f"""
        MATCH (s:Subject {{name: '{subject}'}})-[:HAS_KNOWLEDGE]->(k1:Knowledge)
        OPTIONAL MATCH (k1)-[:HAS_CHILD]->(k2:Knowledge)
        OPTIONAL MATCH (k2)-[:HAS_CHILD]->(k3:Knowledge)
        RETURN s.name as subject, k1.name as k1, k1.level as l1, k2.name as k2, k2.level as l2, k3.name as k3, k3.level as l3
        """

        try:
            with self.driver.session() as session:
                result = session.run(cypher)
                data = [record.data() for record in result]
                # 转换为易读的文本格式
                text_data = []
                for item in data:
                    path = []
                    if item.get("k1"):
                        path.append(f"{item['l1']}: {item['k1']}")
                    if item.get("k2"):
                        path.append(f"{item['l2']}: {item['k2']}")
                    if item.get("k3"):
                        path.append(f"{item['l3']}: {item['k3']}")
                    if path:
                        text_data.append(" > ".join(path))
                return "\n".join(text_data) if text_data else f"未找到{subject}的知识点数据"
        except Exception as e:
            print(f"❌ 查询学科数据失败: {str(e)}")
            return ""

    def get_all_subjects(self) -> List[str]:
        """获取所有已导入的学科"""
        if not self.driver:
            if not self.connect():
                return []

        cypher = "MATCH (s:Subject) RETURN s.name AS subject_name ORDER BY subject_name"
        try:
            with self.driver.session() as session:
                result = session.run(cypher)
                return [record.get("subject_name") for record in result if record.get("subject_name")]
        except Exception as e:
            print(f"❌ 查询学科列表失败: {str(e)}")
            return []

    def close(self):
        """关闭连接"""
        if self.driver:
            self.driver.close()