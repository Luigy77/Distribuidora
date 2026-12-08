"""
produtos.py - Gestão de produtos e estoque + PONTO DE ENTRADA do sistema.

Para executar o sistema:  python produtos.py
Este arquivo cria a conexão com o SQLite, cria as tabelas e abre o menu principal.
"""

import os
import sqlite3

import vendas
import financeiro
from financeiro import (formatar_moeda, ler_texto, ler_inteiro, ler_decimal,
                        confirmar, escolher_produto) 

# O banco fica na mesma pasta do programa, não importa de onde você execute.
CAMINHO_BANCO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gml.db")


# =====================================================================
# BANCO DE DADOS
# =====================================================================

def conectar():
    """Abre (ou cria) o arquivo gml.db e ativa as chaves estrangeiras."""
    conn = sqlite3.connect(CAMINHO_BANCO)
    conn.execute("PRAGMA foreign_keys = ON")   # o SQLite deixa isso desligado por padrão
    return conn


def criar_tabelas(conn):
    """Cria as tabelas na primeira execução (IF NOT EXISTS evita recriar)."""
    conn.executescript(""" 
        CREATE TABLE IF NOT EXISTS produtos (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            nome    TEXT    NOT NULL,
            marca   TEXT    NOT NULL,
            preco   REAL    NOT NULL CHECK (preco >= 0),
            estoque INTEGER NOT NULL CHECK (estoque >= 0),
            ativo   INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS clientes (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            nome     TEXT NOT NULL,
            cpf      TEXT NOT NULL UNIQUE,
            telefone TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS vendas (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL,
            total      REAL    NOT NULL,
            data       TEXT    NOT NULL,
            FOREIGN KEY (cliente_id) REFERENCES clientes (id)
        );

        CREATE TABLE IF NOT EXISTS itens_venda (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            venda_id       INTEGER NOT NULL,
            produto_id     INTEGER NOT NULL,
            quantidade     INTEGER NOT NULL CHECK (quantidade > 0),
            preco_unitario REAL    NOT NULL,
            FOREIGN KEY (venda_id)   REFERENCES vendas (id),
            FOREIGN KEY (produto_id) REFERENCES produtos (id)
        );

        CREATE TABLE IF NOT EXISTS receitas (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            descricao TEXT NOT NULL,
            valor     REAL NOT NULL CHECK (valor > 0),
            data      TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS despesas (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            descricao TEXT NOT NULL,
            valor     REAL NOT NULL CHECK (valor > 0),
            data      TEXT NOT NULL
        );
    """)
    conn.commit()


# =====================================================================
# GESTÃO DE PRODUTOS
# =====================================================================

def mostrar_produto(produto):
    """Imprime um produto no formato do protótipo."""
    id_, nome, marca, preco, estoque = produto
    print(f"ID: {id_}")
    print(f"Nome: {nome}")
    print(f"Marca: {marca}")
    print(f"Preço: {formatar_moeda(preco)}")
    print(f"Estoque: {estoque} unidades")


def cadastrar_produtos(conn):
    print("\n--- CADASTRAR PRODUTO ---")
    nome = ler_texto("Nome: ")
    marca = ler_texto("Marca: ")
    preco = ler_decimal("Preço: R$ ")
    quantidade = ler_inteiro("Quantidade: ", 0)

    conn.execute(
        "INSERT INTO produtos (nome, marca, preco, estoque) VALUES (?, ?, ?, ?)",
        (nome, marca, preco, quantidade))
    conn.commit()
    print("Produto cadastrado com sucesso!")


def listar_produtos(conn):
    print("\n--- LISTAR PRODUTOS ---")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, nome, marca, preco, estoque FROM produtos "
        "WHERE ativo = 1 ORDER BY id")
    produtos = cursor.fetchall()
    if not produtos:
        print("Nenhum produto cadastrado.")
        return
    for produto in produtos:
        mostrar_produto(produto)
        print("-" * 30)


def consultar_produto(conn):
    print("\n--- CONSULTAR PRODUTO ---")
    termo = ler_texto("Digite o nome ou ID: ")
    cursor = conn.cursor()
    if termo.isdigit():
        cursor.execute(
            "SELECT id, nome, marca, preco, estoque FROM produtos "
            "WHERE id = ? AND ativo = 1", (int(termo),))
    else:
        cursor.execute(
            "SELECT id, nome, marca, preco, estoque FROM produtos "
            "WHERE nome LIKE ? AND ativo = 1 ORDER BY id", (f"%{termo}%",))
    resultados = cursor.fetchall()

    if not resultados:
        print("Produto não encontrado.")
        return
    print("Produto encontrado!")
    for produto in resultados:
        mostrar_produto(produto)
        print("-" * 30)


def atualizar_produto(conn):
    print("\n--- ATUALIZAR PRODUTO ---")
    produto = escolher_produto(conn)
    if produto is None:
        return
    id_, nome, marca, preco, estoque = produto
    print(f"Produto: {nome} ({marca}) - {formatar_moeda(preco)} - {estoque} unidades")

    # Enter em branco mantém o valor atual (só para nome e marca)
    novo_nome = input(f"Novo nome [{nome}]: ").strip() or nome
    nova_marca = input(f"Nova marca [{marca}]: ").strip() or marca
    novo_preco = ler_decimal("Novo preço: R$ ")
    nova_quantidade = ler_inteiro("Nova quantidade: ", 0)

    conn.execute(
        "UPDATE produtos SET nome = ?, marca = ?, preco = ?, estoque = ? WHERE id = ?",
        (novo_nome, nova_marca, novo_preco, nova_quantidade, id_))
    conn.commit()
    print("Produto atualizado com sucesso!")


def excluir_produto(conn):
    print("\n--- EXCLUIR PRODUTO ---")
    produto = escolher_produto(conn)
    if produto is None:
        return
    id_, nome = produto[0], produto[1]
    print(f"Produto: {nome}")
    if not confirmar("Tem certeza que deseja excluir? (s/n): "):
        print("Exclusão cancelada.")
        return

    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM itens_venda WHERE produto_id = ?", (id_,))
    tem_vendas = cursor.fetchone()[0] > 0

    if tem_vendas:
        # Produto já foi vendido: apagar destruiria o histórico.
        # Então ele só é "desativado": some das listagens e não pode mais ser vendido.
        cursor.execute("UPDATE produtos SET ativo = 0 WHERE id = ?", (id_,))
        conn.commit()
        print("Produto removido! (Ele possui vendas, então foi mantido no banco "
              "apenas para preservar o histórico.)")
    else:
        cursor.execute("DELETE FROM produtos WHERE id = ?", (id_,))
        conn.commit()
        print("Produto excluído com sucesso!")


def controlar_estoque(conn):
    print("\n--- CONTROLAR ESTOQUE ---")
    produto = escolher_produto(conn)
    if produto is None:
        return
    id_, nome, marca, preco, estoque = produto
    print(f"Produto: {nome}")
    print(f"Quantidade anterior: {estoque}")
    nova = ler_inteiro("Nova quantidade: ", 0)

    conn.execute("UPDATE produtos SET estoque = ? WHERE id = ?", (nova, id_))
    conn.commit()
    print("Estoque atualizado com sucesso!")


def menu_produtos(conn):
    while True:
        print("\n========= GESTÃO DE PRODUTOS =========")
        print("1 - Cadastrar produto")
        print("2 - Listar produtos")
        print("3 - Consultar produto")
        print("4 - Atualizar produto")
        print("5 - Excluir produto")
        print("6 - Controlar estoque")
        print("0 - Voltar")
        opcao = input("Escolha uma opção: ").strip()

        try:
            if opcao == "1":
                cadastrar_produtos(conn)
            elif opcao == "2":
                listar_produtos(conn)
            elif opcao == "3":
                consultar_produto(conn)
            elif opcao == "4":
                atualizar_produto(conn)
            elif opcao == "5":
                excluir_produto(conn)
            elif opcao == "6":
                controlar_estoque(conn)
            elif opcao == "0":
                break
            else:
                print("Opção inválida! Tente novamente.")
        except sqlite3.Error as erro:
            conn.rollback()
            print(f"Erro no banco de dados: {erro}")


# =====================================================================
# MENU PRINCIPAL
# =====================================================================

def menu_principal(conn):
    while True:
        print("\n====================================")
        print("       DISTRIBUIDORA GML")
        print("====================================")
        print("\n1 - Gestão de produtos")
        print("2 - Gestão de vendas")
        print("3 - Relatórios e financeiro")
        print("0 - Sair")
        opcao = input("\nEscolha uma opção: ").strip()

        if opcao == "1":
            menu_produtos(conn)
        elif opcao == "2":
            vendas.menu_vendas(conn)
        elif opcao == "3":
            financeiro.menu_financeiro(conn)
        elif opcao == "0":
            print("Encerrando o sistema. Até logo!")
            break
        else:
            print("Opção inválida! Tente novamente.")


def main():
    conn = conectar()
    try:
        criar_tabelas(conn)
        menu_principal(conn)
    except (KeyboardInterrupt, EOFError):
        print("\nSistema encerrado.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
