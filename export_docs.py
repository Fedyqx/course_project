import json
from sqlalchemy.schema import CreateTable, CreateIndex
from db import Base, engine
import models
from main import app

with open("docs/schema.sql", "w", encoding="utf-8") as f:
    for t in Base.metadata.sorted_tables:
        f.write(str(CreateTable(t).compile(engine)).strip() + ";\n\n")
        for i in t.indexes:
            f.write(str(CreateIndex(i).compile(engine)).strip() + ";\n")
        f.write("\n")

with open("docs/openapi.json", "w", encoding="utf-8") as f:
    json.dump(app.openapi(), f, ensure_ascii=False, indent=2)

print("Готово: docs/schema.sql и docs/openapi.json")