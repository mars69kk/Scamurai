from google.cloud import firestore

db = firestore.Client(project="scamurai-516806", database="scamurai")
for doc_id in [
    "0283e42f-9d40-4023-9544-331a04635d8f",
    "24dddb7b-56fb-4c73-b62e-c53d8ce84d95",
]:
    db.collection("calls").document(doc_id).delete()
print("CLEANED_PREV_DOCS")
