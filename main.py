# main.py
from app import app
from neo4j_connector import Neo4jConnector

# 初始化Neo4j连接
connector = Neo4jConnector()
connector.connect()

# 启动Flask应用
if __name__ == "__main__":
    print("🚀 多学科知识图谱系统启动中...")
    print("🌐 访问地址：http://127.0.0.1:5000")
    print("🔑 DeepSeek API Key：sk-804aec9af71e4a5b908a1e30bdcc64dd")
    print("⚠️  请确保Neo4j服务已启动，密码为：liaoxiran310*")
    app.run(debug=True, host='0.0.0.0', port=5000)