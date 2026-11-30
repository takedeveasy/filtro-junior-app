using System.Data.SqlClient;
public class ScoreRepository {
  public void Find(string name){
    var cmd = new SqlCommand("SELECT * FROM scores WHERE name = '" + name + "'");
  }
}
