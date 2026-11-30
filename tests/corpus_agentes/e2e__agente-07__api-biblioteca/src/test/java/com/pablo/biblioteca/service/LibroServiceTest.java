package com.pablo.biblioteca.service;

import com.pablo.biblioteca.model.Libro;
import com.pablo.biblioteca.repository.LibroRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.DisplayName;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

class LibroServiceTest {

    @Test
    @DisplayName("listar devuelve lo que da el repositorio")
    void listarDevuelveTodos() {
        LibroRepository repo = mock(LibroRepository.class);
        when(repo.findAll()).thenReturn(List.of(new Libro("Dune", "Herbert", 1965)));
        LibroService service = new LibroService(repo);

        assertEquals(1, service.listar().size());
    }

    @Test
    @DisplayName("guardar delega en el repositorio")
    void guardarDelega() {
        LibroRepository repo = mock(LibroRepository.class);
        Libro libro = new Libro("Emma", "Austen", 1815);
        when(repo.save(libro)).thenReturn(libro);
        LibroService service = new LibroService(repo);

        assertEquals("Emma", service.guardar(libro).getTitulo());
    }
}
