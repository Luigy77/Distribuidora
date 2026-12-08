"""
vendas.py - Cadastro de clientes e registro de vendas.

Importa apenas o financeiro.py (funções auxiliares).
"""

import sqlite3 
from financeiro import (formatar_moeda, formatar_data, data_agora, ler_texto,
                        ler_inteiro, confirmar, escolher_produto)


# =====================================================================
# CLIENTES
# =====================================================================

def somente_digitos(texto):
    return "".join(c for c in texto if c.isdigit())


def cadastrar_cliente(conn):
    print("\n--- CADASTRAR CLIENTE ---")
    nome = ler_texto("Nome: ")

    while True:
        digitos = somente_digitos(ler_texto("CPF: "))
        if len(digitos) == 11:
            break 
        print("Erro: o CPF deve ter 11 números.")
    # padroniza: 12345678900 -> 123.456.789-00
    cpf = f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"

    while True:
        telefone = ler_texto("Telefone: ")
        if len(somente_digitos(telefone)) >= 10:
            break
        print("Erro: o telefone deve ter DDD + número (mínimo 10 dígitos).")

    try:
        conn.execute(
            "INSERT INTO clientes (nome, cpf, telefone) VALUES (?, ?, ?)",
            (nome, cpf, telefone))
        conn.commit()
        print("Cliente cadastrado com sucesso!")
    except sqlite3.IntegrityError:
        conn.rollback()
        print("Erro: já existe um cliente com esse CPF.")


def listar_cliente(conn):
    print("\n--- LISTAR CLIENTES ---")
    cursor = conn.cursor()
    cursor.execute("SELECT id, nome, cpf, telefone FROM clientes ORDER BY id")
    clientes = cursor.fetchall()
    if not clientes:
        print("Nenhum cliente cadastrado.")
        return
    for id_, nome, cpf, telefone in clientes:
        print(f"ID: {id_} | {nome} | CPF: {cpf} | Tel: {telefone}")


def escolher_cliente(conn):
    """Busca cliente por ID ou parte do nome. Retorna (id, nome) ou None."""
    termo = ler_texto("Cliente (nome ou ID): ")
    cursor = conn.cursor()
    if termo.isdigit():
        cursor.execute("SELECT id, nome FROM clientes WHERE id = ?", (int(termo),))
    else:
        cursor.execute("SELECT id, nome FROM clientes WHERE nome LIKE ? ORDER BY id",
                       (f"%{termo}%",))
    resultados = cursor.fetchall()

    if not resultados:
        print("Erro: cliente não encontrado. Cadastre-o primeiro.")
        return None
    if len(resultados) == 1:
        return resultados[0]

    print("Vários clientes encontrados:")
    for c in resultados:
        print(f"  ID {c[0]} - {c[1]}")
    id_escolhido = ler_inteiro("Digite o ID do cliente desejado: ", 1)
    for c in resultados:
        if c[0] == id_escolhido:
            return c
    print("Erro: ID não está na lista.")
    return None


# =====================================================================
# VENDAS
# =====================================================================

def calcular_total(carrinho):
    """Mostra o cálculo de cada item e devolve o total da compra."""
    print("\n--- CALCULAR TOTAL ---")
    total = 0.0
    for item in carrinho.values():
        subtotal = item["quantidade"] * item["preco"]
        total += subtotal
        print(f"Produto: {item['nome']}")
        print(f"Quantidade: {item['quantidade']}")
        print(f"Preço unitário: {formatar_moeda(item['preco'])}")
    total = round(total, 2)
    print(f"Total da compra: {formatar_moeda(total)}")
    return total


def atualizar_estoque_venda(cursor, produto_id, quantidade):
    """
    Desconta a quantidade vendida do estoque. NÃO faz commit: quem chama
    (registrar_venda) controla a transação. Retorna (estoque_anterior, estoque_atual).
    """
    cursor.execute("SELECT estoque FROM produtos WHERE id = ?", (produto_id,))
    anterior = cursor.fetchone()[0]
    if quantidade > anterior:
        raise ValueError("estoque insuficiente no momento da confirmação")
    cursor.execute("UPDATE produtos SET estoque = estoque - ? WHERE id = ?",
                   (quantidade, produto_id))
    return anterior, anterior - quantidade


def registrar_venda(conn):
    print("\n--- REGISTRAR VENDA ---")
    cliente = escolher_cliente(conn)
    if cliente is None:
        return
    print(f"Cliente: {cliente[1]}")

    carrinho = {}   # produto_id -> dados do item
    while True:
        produto = escolher_produto(conn)
        if produto is not None:
            produto_id, nome, marca, preco, estoque = produto
            quantidade = ler_inteiro("Quantidade: ", 1)    # não aceita 0 nem negativo
            ja_no_carrinho = carrinho[produto_id]["quantidade"] if produto_id in carrinho else 0

            if quantidade + ja_no_carrinho > estoque:
                print(f"Erro: estoque insuficiente. Disponível: {estoque - ja_no_carrinho} unidade(s).")
            elif produto_id in carrinho:
                carrinho[produto_id]["quantidade"] += quantidade
                print("Quantidade somada ao item já adicionado.")
            else:
                carrinho[produto_id] = {"nome": nome, "preco": preco, "quantidade": quantidade}
                print("Produto adicionado à venda.")

        if not confirmar("Adicionar/tentar outro produto? (s/n): "):
            break

    if not carrinho:
        print("Venda cancelada: nenhum produto foi adicionado.")
        return

    total = calcular_total(carrinho)
    if not confirmar("Confirmar venda? (s/n): "):
        print("Venda cancelada.")
        return

    # ---- TRANSAÇÃO: ou grava tudo (venda + itens + estoque) ou nada ----
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO vendas (cliente_id, total, data) VALUES (?, ?, ?)",
            (cliente[0], total, data_agora()))
        venda_id = cursor.lastrowid

        atualizacoes = []
        for produto_id, item in carrinho.items():
            cursor.execute(
                "INSERT INTO itens_venda (venda_id, produto_id, quantidade, preco_unitario) "
                "VALUES (?, ?, ?, ?)",
                (venda_id, produto_id, item["quantidade"], item["preco"]))
            anterior, atual = atualizar_estoque_venda(cursor, produto_id, item["quantidade"])
            atualizacoes.append((item["nome"], anterior, item["quantidade"], atual))

        conn.commit()          # só aqui tudo é gravado de verdade
    except (sqlite3.Error, ValueError) as erro:
        conn.rollback()        # qualquer falha desfaz tudo
        print(f"Erro: venda NÃO registrada ({erro}). Nada foi alterado.")
        return

    print(f"\nVenda {venda_id} registrada com sucesso!")
    for nome, anterior, vendida, atual in atualizacoes:
        print("\n--- ATUALIZAR ESTOQUE DA VENDA ---")
        print(f"Produto: {nome}")
        print(f"Estoque anterior: {anterior}")
        print(f"Quantidade vendida: {vendida}")
        print(f"Estoque atual: {atual}")


def calcular_vendas(conn):
    """Consulta as vendas realizadas (JOIN entre vendas, clientes, itens e produtos)."""
    print("\n--- CONSULTAR VENDAS ---")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT v.id, v.data, c.nome, v.total "
        "FROM vendas v JOIN clientes c ON c.id = v.cliente_id "
        "ORDER BY v.id")
    vendas = cursor.fetchall()
    if not vendas:
        print("Nenhuma venda realizada.")
        return

    for venda_id, data, cliente, total in vendas:
        print(f"\nVenda {venda_id}:")
        print(f"Data: {formatar_data(data)}")
        print(f"Cliente: {cliente}")
        cursor.execute(
            "SELECT p.nome, i.quantidade, i.preco_unitario "
            "FROM itens_venda i JOIN produtos p ON p.id = i.produto_id "
            "WHERE i.venda_id = ?", (venda_id,))
        for nome, quantidade, preco in cursor.fetchall():
            print(f"Produto: {nome}")
            print(f"Quantidade: {quantidade}")
            print(f"Preço unitário: {formatar_moeda(preco)}")
        print(f"Total: {formatar_moeda(total)}")


# =====================================================================
# SUBMENU
# =====================================================================

def menu_vendas(conn):
    while True:
        print("\n========= GESTÃO DE VENDAS =========")
        print("1 - Cadastrar cliente")
        print("2 - Listar clientes")
        print("3 - Registrar venda")
        print("4 - Consultar vendas")
        print("0 - Voltar")
        opcao = input("Escolha uma opção: ").strip()

        try:
            if opcao == "1":
                cadastrar_cliente(conn)
            elif opcao == "2":
                listar_cliente(conn)
            elif opcao == "3":
                registrar_venda(conn)
            elif opcao == "4":
                calcular_vendas(conn)
            elif opcao == "0":
                break
            else:
                print("Opção inválida! Tente novamente.")
        except sqlite3.Error as erro:
            conn.rollback()
            print(f"Erro no banco de dados: {erro}")
