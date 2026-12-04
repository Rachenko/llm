"""สัปดาห์ 3 - ตัวอย่างที่ 9: แชทบอท RAG เวอร์ชันใช้งานจริงขึ้น

ต่อยอดจากตัวอย่าง 6 อีก 3 อย่าง:
  1. ค้นจาก ChromaDB (ตัวอย่าง 7) รวมเอกสาร PDF (ตัวอย่าง 8) และบอกเลขหน้าที่อ้างอิง
  2. Query rewriting: แก้ปัญหาของตัวอย่าง 6 ที่ถามต่อเนื่องแบบ "แล้วโบนัสล่ะ" แล้วค้นไม่เจอ
     โดยให้ LLM เขียนคำถามใหม่ให้ครบในตัวก่อน แล้วค่อยเอาไปค้น
  3. Streaming: แสดงคำตอบทีละคำระหว่างที่โมเดลกำลังพิมพ์ เหมือน ChatGPT ไม่ต้องรอจนตอบเสร็จ

รัน: python 09_rag_chat_v2.py  (พิมพ์ exit เพื่อออก)
"""

import ollama

from rag_utils import CHAT_MODEL, RAG_SYSTEM_PROMPT, build_context
from vector_store import get_collection, search, source_label, sync_documents

REWRITE_PROMPT = """รวม "คำถามก่อนหน้า" กับ "คำถามต่อเนื่อง" เป็นคำถามเดียวที่อ่านแล้วเข้าใจได้โดยไม่ต้องรู้คำถามก่อนหน้า
ถ้าคำถามต่อเนื่องเป็นเรื่องใหม่ที่ไม่เกี่ยวกัน ให้ตอบคำถามต่อเนื่องเดิม
ตอบเฉพาะคำถามที่รวมแล้ว 1 บรรทัด ห้ามตอบคำถาม

คำถามก่อนหน้า: ลาพักร้อนได้กี่วัน
คำถามต่อเนื่อง: แล้วลากิจล่ะ
รวมเป็นคำถามเดียว: ลากิจได้กี่วัน

คำถามก่อนหน้า: ทำงานมา 3 ปี ลาพักร้อนได้กี่วัน
คำถามต่อเนื่อง: แล้วใช้ไม่หมดยกไปปีหน้าได้ไหม
รวมเป็นคำถามเดียว: ทำงานมา 3 ปี วันลาพักร้อนที่ใช้ไม่หมดยกไปปีหน้าได้ไหม

คำถามก่อนหน้า: อายุงาน 1 ปี ลาพักร้อนได้กี่วัน และยกไปปีหน้าได้ไหม
คำถามต่อเนื่อง: ถ้าทำมา 5 ปีล่ะ
รวมเป็นคำถามเดียว: อายุงาน 5 ปี ลาพักร้อนได้กี่วัน และยกไปปีหน้าได้ไหม

คำถามก่อนหน้า: WFH ได้สัปดาห์ละกี่วัน
คำถามต่อเนื่อง: ถ้าเป็นพนักงานทดลองงานล่ะ
รวมเป็นคำถามเดียว: พนักงานทดลองงาน WFH ได้สัปดาห์ละกี่วัน

คำถามก่อนหน้า: เบิกค่าแท็กซี่ได้ไหม
คำถามต่อเนื่อง: รหัสผ่านต้องยาวกี่ตัว
รวมเป็นคำถามเดียว: รหัสผ่านต้องยาวกี่ตัว

คำถามก่อนหน้า: {previous}
คำถามต่อเนื่อง: {question}
รวมเป็นคำถามเดียว:"""


def rewrite_question(previous_question, question):
    """รวมคำถามต่อเนื่องกับคำถามก่อนหน้า เช่น "ได้เกรด A ขึ้นเงินเดือนกี่เปอร์เซ็นต์" + "แล้วโบนัสล่ะ"

    ตัวอย่างใน prompt (few-shot) สำคัญมากกับโมเดลเล็ก ลองลบออกแล้วจะเห็นว่ามันเขียนคำถามมั่วขึ้น
    """
    if previous_question is None:
        return question  # คำถามแรก ไม่มีอะไรให้รวม
    response = ollama.chat(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": REWRITE_PROMPT.format(previous=previous_question, question=question)}],
        options={"temperature": 0},
    )
    return response["message"]["content"].strip().splitlines()[0]


collection = get_collection()
sync_documents(collection)

chat_history = [{"role": "system", "content": RAG_SYSTEM_PROMPT}]
previous_search_question = None  # คำถามที่ใช้ค้นรอบก่อน (แบบที่รวมแล้ว) ใช้รวมกับคำถามรอบถัดไป

print("ถามเรื่องการลา WFH เบิกค่าใช้จ่าย IT สวัสดิการ หรือการประเมินผลงาน/ขึ้นเงินเดือนได้เลย (พิมพ์ exit เพื่อออก)")
print("ลองถามต่อเนื่อง: ได้เกรด A ขึ้นเงินเดือนกี่เปอร์เซ็นต์ -> แล้วโบนัสล่ะ")
print("หรือ: ลาพักร้อนต้องยื่นล่วงหน้ากี่วัน -> ถ้าลาติดกันเกิน 5 วันล่ะ\n")

while True:
    question = input("คุณ: ").strip()
    if question.lower() == "exit":
        break
    if not question:
        continue

    search_question = rewrite_question(previous_search_question, question)
    if search_question != question:
        print(f"(ค้นด้วยคำถาม: {search_question})")

    found_chunks = search(collection, search_question, top_k=3)
    context = build_context(found_chunks)
    messages_for_this_turn = chat_history + [
        {"role": "user", "content": f"เอกสารอ้างอิง:\n{context}\n\nคำถาม: {search_question}"}
    ]

    # stream=True: ได้คำตอบกลับมาเป็นชิ้นเล็กๆ ทยอยมา แทนที่จะได้ทีเดียวตอนจบ
    print("โมเดล: ", end="", flush=True)
    assistant_reply = ""
    for response_piece in ollama.chat(
        model=CHAT_MODEL, messages=messages_for_this_turn, options={"temperature": 0}, stream=True
    ):
        text_piece = response_piece["message"]["content"]
        print(text_piece, end="", flush=True)
        assistant_reply += text_piece
    print()

    previous_search_question = search_question
    chat_history.append({"role": "user", "content": question})
    chat_history.append({"role": "assistant", "content": assistant_reply})

    sources = sorted({source_label(chunk) for chunk in found_chunks})
    print(f"(อ้างอิง: {', '.join(sources)})\n")
