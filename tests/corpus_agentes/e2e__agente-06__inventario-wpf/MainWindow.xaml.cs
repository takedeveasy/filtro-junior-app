using System.Windows;
using Inventario.Datos;
using Inventario.ViewModels;

namespace Inventario;

public partial class MainWindow : Window
{
    public MainWindow()
    {
        InitializeComponent();
        DataContext = new MainViewModel(new ProductoRepositorio());
    }
}
