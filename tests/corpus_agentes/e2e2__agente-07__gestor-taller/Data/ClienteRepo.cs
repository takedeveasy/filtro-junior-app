using Microsoft.Data.SqlClient;
public class ClienteRepo { public void Buscar(string n){ var q = "SELECT * FROM Clientes WHERE Nombre = '" + n + "'"; } }
