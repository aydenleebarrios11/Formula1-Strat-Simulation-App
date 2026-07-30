from db import get_connection, get_or_create_circuit

conn = get_connection()

circuit_id = get_or_create_circuit(conn, "Silverstone Circuit", "United Kingdom", "Silverstone")
print("First call:", circuit_id)

circuit_id_again = get_or_create_circuit(conn, "Silverstone Circuit", "United Kingdom", "Silverstone")
print("Second call:", circuit_id_again)

conn.close()
