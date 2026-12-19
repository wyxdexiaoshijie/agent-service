# 这是一个示例 Python 脚本。

# 按 Shift+F10 执行或将其替换为您的代码。
# 按 双击 Shift 在所有地方搜索类、文件、工具窗口、操作和设置。


def print_hi(name):
    # 在下面的代码行中使用断点来调试脚本。
    print(f'Hi, {name}')  # 按 Ctrl+F8 切换断点。


# 按装订区域中的绿色按钮以运行脚本。
if __name__ == '__main__':
    print_hi('PyCharm')

# 访问 https://www.jetbrains.com/help/pycharm/ 获取 PyCharm 帮助

"""
langchin
1.使用init_chat_model自定义创建模型,手动调整api_key,base_url,温度,thinking(思考方式)等
2.使用Pydantic定义baseModel类,手动封装LLM的输出结构数据,严格控制LLM的结构化输出
3.调用MCP实现XX，Agent自行识别调度
4.使用PostgreSaver存储Checkpointer，实现对会话历史的可回溯、可跳转逻辑
5.使用SSE+ fetch+readableStream实现agent的流式输出，重点内容加粗
6.将查库逻辑封装为tool calling，通过函数签名严格限制入参数量和类型，保证agent调用tool的稳定性
7.接入langSmith，保证实时观测，了解agent的内部运行流程
8.采用Agentic RAG，将知识检索封装为tool，由Agent自主判断检索时机，降低冗余召回
9.混合检索
10.MinerU 对复杂图表切块chunk，使用qwen-embedding，vectorStore，
11.召回评测集——至少 30~50 
12/父子块切分，子块检索，父块生成，保证检索的精确性和信息完整度

租车
1.实现markdown的解析引擎，实现文本+车型列表的完整方案推荐
  两层解析器：先按行做块级解析，处理代码块、表格、标题、列表、段落，产出一个带类型的 block 数组；再对每个 block
做行内解析，用正则分词处理链接、加粗、行内代码和自定义引用 token；最后用一个 switch 把 AST 映射成 React 组件
"""

"""
- 离线阶段：负责构建知识库
  1. 知识加载：读取各种来源的知识库数据，解析、清洗数据，形成文档（Documents）。
  2. 知识切分：把清洗后的知识文档切分成一个个的知识片段（Chunks）
  3. 向量化：利用向量模型将知识片段转为向量，使得语义相近的文本在该向量空间中彼此邻近
  4. 存储向量：将处理好的向量及对应的知识片段存入向量数据库
- 在线阶段：负责检索知识，生成回答
  1. 问题向量化：利用向量模型（必须与离线阶段同一个模型）将用户问题转为向量
  2. 知识召回：在向量数据库中检索与问题向量最相似的文档的TopN
  3. 生成回答：把检索到的知识片段与用户提问组织为新提示词，发给大模型，生成回答
  
  
  - 离线阶段
  1. 知识加载：LangChain提供了Document Loader组件
  2. 知识切分：LangChain提供了Text Splitter组件
  3. 向量化：LangChain提供了Embeddings接口，兼容各类向量模型
  4. 存储向量：LangChain提供了VectorStore接口，兼容各类向量数据库
- 在线阶段：负责检索知识，生成回答
  1. 问题向量化：同样基于Embeddings模型接口
  2. 知识召回：LangChain提供了VectorStore组件，简化知识片段的检索操作
  3. 生成回答：拼接召回知识片段和用户问题，调用模型即可


MinerU 处理复杂的多图表文件
"""