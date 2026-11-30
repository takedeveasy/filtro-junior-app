package com.elena;
import java.sql.*;
public class Dao { public ResultSet buscar(Connection c,String nombre) throws SQLException {
 Statement st=c.createStatement(); return st.executeQuery("SELECT * FROM producto WHERE nombre = '" + nombre + "'"); } }
