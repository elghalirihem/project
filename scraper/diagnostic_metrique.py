import chromadb

client_chroma = chromadb.PersistentClient(path="./chroma_db")
collection = client_chroma.get_collection("astree")

print("Métadonnées de la collection :")
print(collection.metadata)