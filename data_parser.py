# data_parser.py
import docx
import re
from typing import Optional


class UniversalDataParser:
    """通用资料解析器，支持Word/TXT等格式，提取纯文本"""

    @staticmethod
    def parse_file(file_path: str) -> Optional[str]:
        """
        通用文件解析，支持.docx/.txt格式
        :param file_path: 文件路径
        :return: 纯文本内容
        """
        try:
            # 解析Word文档
            if file_path.endswith(".docx"):
                doc = docx.Document(file_path)
                full_text = []
                for para in doc.paragraphs:
                    if para.text.strip():
                        full_text.append(para.text.strip())
                return "\n".join(full_text)

            # 解析TXT文件
            elif file_path.endswith(".txt"):
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read()

            else:
                print(f"不支持的文件格式：{file_path}")
                return None

        except Exception as e:
            print(f"文件解析失败: {str(e)}")
            return None


# 测试示例
if __name__ == "__main__":
    parser = UniversalDataParser()
    text = parser.parse_file("测试资料.docx")
    print("解析结果：", text)