"""ฟังก์ชันที่ใช้ร่วมกันใน Week 3 (Vector database + PDF)

Week 2 เก็บ vector ไว้ในไฟล์ index.json แล้ววนลูปเทียบทีละชิ้นเอง
Week 3 เปลี่ยนไปเก็บใน ChromaDB (vector database) ซึ่งทำให้เราได้:
  - ค้นหาเร็ว แม้มีเอกสารเป็นแสนชิ้น (ใช้ index แบบ HNSW ไม่ต้องเทียบทุกชิ้น)
  - กรองด้วย metadata ได้ เหมือน WHERE ใน SQL เช่น ค้นเฉพาะไฟล์ leave-policy.md
  - เพิ่ม/ลบ/อัปเดตเอกสารทีละไฟล์ได้ ไม่ต้องสร้าง index ใหม่ทั้งหมด

เทียบ C#: ChromaDB เหมือน SQLite ที่มีคอลัมน์ vector ไฟล์ database อยู่ในโฟลเดอร์ chroma_db/
"""

from pathlib import Path

import chromadb
import pymupdf
from chromadb.config import Settings

from rag_utils import DATA_FOLDER, embed_texts, split_into_chunks

CHROMA_FOLDER = Path(__file__).parent / "chroma_db"
COLLECTION_NAME = "company_documents"  # collection = ตาราง 1 ตาราง


def get_collection():
    """เปิด database (สร้างใหม่ถ้ายังไม่มี) แล้วคืนค่า collection ที่ใช้เก็บชิ้นเอกสาร"""
    client = chromadb.PersistentClient(path=str(CHROMA_FOLDER), settings=Settings(anonymized_telemetry=False))
    # space = cosine: วัดความใกล้ด้วย cosine similarity แบบเดียวกับ Week 2
    return client.get_or_create_collection(name=COLLECTION_NAME, configuration={"hnsw": {"space": "cosine"}})


def load_pdf_chunks(pdf_path, chunk_size=500, overlap_lines=2):
    """อ่าน PDF ทีละหน้า แล้วหั่นเป็นชิ้นละประมาณ chunk_size ตัวอักษร

    PDF ไม่มีหัวข้อ "## " ให้ตัดแบบ markdown จึงตัดตามความยาวแทน โดยตัดที่ท้ายบรรทัด ไม่ตัดกลางคำ
    overlap_lines = เอา 2 บรรทัดสุดท้ายของชิ้นก่อนหน้ามาใส่หัวชิ้นถัดไปด้วย
    กันประโยคที่ถูกตัดครึ่งระหว่าง 2 ชิ้นหายไป (เรียกว่า chunk overlap)
    เก็บเลขหน้าไว้ด้วย เพื่อบอกผู้ใช้ได้ว่าคำตอบมาจากหน้าไหน
    """
    chunks = []
    with pymupdf.open(pdf_path) as pdf:
        document_title = pdf[0].get_text().splitlines()[0].strip()
        for page_number, page in enumerate(pdf, start=1):
            lines = [line.strip() for line in page.get_text().splitlines() if line.strip()]

            current_lines = []
            for line in lines:
                if current_lines and len("\n".join(current_lines + [line])) > chunk_size:
                    chunks.append({"page": page_number, "lines": current_lines})
                    current_lines = current_lines[-overlap_lines:]
                current_lines.append(line)
            if current_lines:
                chunks.append({"page": page_number, "lines": current_lines})

    result = []
    for chunk in chunks:
        # ใส่ชื่อเอกสารไว้หน้าทุกชิ้นแบบ Week 2 (ยกเว้นชิ้นแรกที่ขึ้นต้นด้วยชื่อเอกสารอยู่แล้ว)
        if chunk["lines"][0] != document_title:
            chunk["lines"] = [document_title] + chunk["lines"]
        result.append({"source": pdf_path.name, "page": chunk["page"], "text": "\n".join(chunk["lines"])})
    return result


def load_file_chunks(file_path):
    """หั่นไฟล์ 1 ไฟล์เป็นชิ้น: .md ใช้วิธีของ Week 2 (ตัดตามหัวข้อ), .pdf ตัดตามความยาว"""
    if file_path.suffix == ".pdf":
        return load_pdf_chunks(file_path)
    document = {"source": file_path.name, "text": file_path.read_text(encoding="utf-8")}
    return split_into_chunks(document)


def sync_documents(collection):
    """ทำให้ database ตรงกับไฟล์ในโฟลเดอร์ data/

    - ไฟล์ใหม่ หรือไฟล์ที่ถูกแก้ไขหลัง index ครั้งก่อน: embed แล้วเพิ่มเข้า database
    - ไฟล์ที่ถูกลบออกจาก data/: ลบชิ้นของไฟล์นั้นออกจาก database
    - ไฟล์ที่ไม่เปลี่ยน: ข้าม ไม่ต้อง embed ใหม่
    """
    files_on_disk = {path.name: path for path in sorted(DATA_FOLDER.iterdir()) if path.suffix in (".md", ".pdf")}

    stored_metadatas = collection.get(include=["metadatas"])["metadatas"]
    stored_modified_time = {metadata["source"]: metadata["modified_time"] for metadata in stored_metadatas}

    for source in stored_modified_time.keys() - files_on_disk.keys():
        collection.delete(where={"source": source})
        print(f"  ลบ {source} (ไม่มีไฟล์แล้ว)")

    for file_name, file_path in files_on_disk.items():
        modified_time = file_path.stat().st_mtime
        if stored_modified_time.get(file_name) == modified_time:
            continue

        collection.delete(where={"source": file_name})
        chunks = load_file_chunks(file_path)
        vectors = embed_texts([chunk["text"] for chunk in chunks])
        collection.add(
            ids=[f"{file_name}#{chunk_number}" for chunk_number in range(len(chunks))],
            documents=[chunk["text"] for chunk in chunks],
            embeddings=vectors,
            # metadata = คอลัมน์อื่นๆ ที่ใช้กรอง (WHERE) หรือแสดงผลได้ (page 0 = ไฟล์ที่ไม่มีเลขหน้า)
            metadatas=[
                {"source": file_name, "page": chunk.get("page", 0), "modified_time": modified_time}
                for chunk in chunks
            ],
        )
        print(f"  เพิ่ม {file_name}: {len(chunks)} ชิ้น")


def search(collection, question, top_k=3, source=None):
    """ค้นชิ้นเอกสารที่ใกล้คำถามที่สุด top_k ชิ้น ส่ง source มาถ้าจะค้นเฉพาะไฟล์นั้น

    เทียบ SQL: SELECT TOP 3 * FROM company_documents WHERE source = @source ORDER BY ความใกล้ DESC
    """
    question_vector = embed_texts([question])[0]
    result = collection.query(
        query_embeddings=[question_vector],
        n_results=top_k,
        where={"source": source} if source else None,
    )

    found_chunks = []
    for text, metadata, distance in zip(result["documents"][0], result["metadatas"][0], result["distances"][0]):
        found_chunks.append(
            {
                "source": metadata["source"],
                "page": metadata["page"],
                "text": text,
                "score": 1 - distance,  # Chroma คืนค่า distance (ยิ่งน้อยยิ่งใกล้) แปลงกลับเป็น similarity แบบ Week 2
            }
        )
    return found_chunks


def source_label(chunk):
    """ชื่อไฟล์ + เลขหน้า (ถ้ามี) เช่น "performance-review-2569.pdf หน้า 2" """
    if chunk["page"]:
        return f"{chunk['source']} หน้า {chunk['page']}"
    return chunk["source"]
