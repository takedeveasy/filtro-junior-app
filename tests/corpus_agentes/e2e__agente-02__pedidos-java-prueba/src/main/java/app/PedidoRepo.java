package app;

import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;

public class PedidoRepo {
    private final Connection conn;

    public PedidoRepo(Connection conn) {
        this.conn = conn;
    }

    public ResultSet buscarPorCliente(String cliente) throws Exception {
        Statement st = conn.createStatement();
        String sql = "SELECT * FROM pedidos WHERE cliente = '" + cliente + "'";
        return st.executeQuery(sql);
    }
}
