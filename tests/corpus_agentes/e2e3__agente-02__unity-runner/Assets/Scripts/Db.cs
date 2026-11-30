public class Db { public string Q(string name){ var cmd = "SELECT * FROM users WHERE name = '" + name + "'"; return cmd; } }
