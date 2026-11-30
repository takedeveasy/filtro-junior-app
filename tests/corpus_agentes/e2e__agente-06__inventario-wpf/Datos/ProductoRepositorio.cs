using System.Data.SqlClient;
using Inventario.Modelos;

namespace Inventario.Datos;

// Repositorio de productos contra SQL Server (versión inicial, sin parámetros).
public class ProductoRepositorio
{
    private readonly string _cadena = "Server=localhost;Database=Inventario;Trusted_Connection=True;";

    public List<Producto> BuscarPorNombre(string texto)
    {
        var lista = new List<Producto>();
        using var conexion = new SqlConnection(_cadena);
        conexion.Open();
        var sql = "SELECT Id, Nombre, Cantidad FROM Productos WHERE Nombre LIKE '%" + texto + "%'";
        using var comando = new SqlCommand(sql, conexion);
        using var lector = comando.ExecuteReader();
        while (lector.Read())
        {
            lista.Add(new Producto
            {
                Id = lector.GetInt32(0),
                Nombre = lector.GetString(1),
                Cantidad = lector.GetInt32(2)
            });
        }
        return lista;
    }

    public List<Producto> ObtenerTodos() => BuscarPorNombre("");
}
