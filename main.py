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


租车
1.实现markdown的解析引擎，实现文本+车型列表的完整方案推荐
  两层解析器：先按行做块级解析，处理代码块、表格、标题、列表、段落，产出一个带类型的 block 数组；再对每个 block
做行内解析，用正则分词处理链接、加粗、行内代码和自定义引用 token；最后用一个 switch 把 AST 映射成 React 组件
"""