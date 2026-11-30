using Microsoft.Data.SqlClient;
namespace GestorTaller.Data;
public class ReparacionRepo {
  private readonly string _cs;
  public ReparacionRepo(string cs) { _cs = cs; }
  public List<string> Listar() {
    var r = new List<string>();
    using var c = new SqlConnection(_cs); c.Open();
    using var cmd = new SqlCommand("SELECT Matricula FROM Reparaciones WHERE Estado = @e", c);
    cmd.Parameters.AddWithValue("@e", "Abierta");
    using var rd = cmd.ExecuteReader(); while (rd.Read()) r.Add(rd.GetString(0));
    return r;
  }
}
