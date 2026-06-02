---
name: wordcount
description: "Đếm từ trong một chuỗi văn bản và trả về các từ phổ biến nhất."
parameters:
  type: object
  properties:
    text: {type: string, default: "", description: "Văn bản cần đếm"}
    top_k: {type: integer, default: 5, description: "Số từ phổ biến nhất trả về"}
  required: [text]

usage:
  python -c "from tools.wordcount.tool import wordcount; print(wordcount('hello hello world'))"

notes:
  - Tool này hữu ích để nhanh chóng nhận biết các từ khóa trong văn bản trả về từ các công cụ tìm kiếm/nguồn.
