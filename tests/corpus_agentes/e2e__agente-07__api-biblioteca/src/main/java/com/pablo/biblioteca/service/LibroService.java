package com.pablo.biblioteca.service;

import com.pablo.biblioteca.model.Libro;
import com.pablo.biblioteca.repository.LibroRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class LibroService {

    private final LibroRepository repository;

    public LibroService(LibroRepository repository) {
        this.repository = repository;
    }

    public List<Libro> listar() {
        return repository.findAll();
    }

    public Libro guardar(Libro libro) {
        return repository.save(libro);
    }

    public List<Libro> buscarPorTitulo(String titulo) {
        return repository.buscarPorTituloExacto(titulo);
    }
}
