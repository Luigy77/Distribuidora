"""
financeiro.py - Receitas, despesas e relatórios financeiros.

Este módulo NÃO importa os outros dois. Por isso ele também guarda as
funções auxiliares (leitura de dados, formatação) usadas por todo o sistema.
Cadeia de importação: produtos.py -> vendas.py -> financeiro.py
"""

import math
from datetime import datetime


# =====================================================================
# FUNÇÕES AUXILIARES (usadas por produtos.py, vendas.py e financeiro.py)
# =====================================================================

def formatar_moeda(valor):
    """1234.5 -> 'R$ 1.234,50'"""
    sinal = "-" if valor < 0 else ""
    texto = f"{abs(valor):,.2f}"                       # 1,234.50
    texto = texto.replace(",", "#").replace(".", ",").replace("#", ".")
    return f"{sinal}R$ {texto}"


def data_agora():
    """Data/hora atual no formato que será gravado no banco."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def formatar_data(texto):
    """'2026-12-01 14:30:00' -> '01/12/2026 14:30'"""
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")


def ler_texto(mensagem):
    """Pede um texto e não aceita campo vazio."""
    while True:
        valor = input(mensagem).strip()
        if valor:
            return valor
        print("Erro: o campo não pode ficar vazio.")


def ler_inteiro(mensagem, minimo=0):
    """Pede um número inteiro maior ou igual a 'minimo'."""
    while True:
        try:
            valor = int(input(mensagem).strip())
        except ValueError:
            print("Erro: digite um número inteiro.") 
            continue
        if valor < minimo:
            print(f"Erro: o valor mínimo permitido é {minimo}.")
            continue
        return valor


def ler_decimal(mensagem, permitir_zero=True):
    """Pede um valor em reais (aceita vírgula). Não aceita negativos."""
    while True:
        texto = input(mensagem).strip().replace("R$", "").replace(" ", "").replace(",", ".")
        try:
            valor = float(texto)
        except ValueError:
            print("Erro: digite um valor numérico (ex.: 120,00).")
            continue
        if not math.isfinite(valor):
            print("Erro: valor inválido.")
            continue
        if valor < 0:
            print("Erro: o valor não pode ser negativo.") 
            continue
        if valor == 0 and not permitir_zero:
            print("Erro: o valor deve ser maior que zero.")
            continue
        return round(valor, 2)


def confirmar(mensagem):
    """Pergunta s/n. Retorna True para 's' ou 'sim'."""
    return input(mensagem).strip().lower() in ("s", "sim")


def escolher_produto(conn, mensagem="Digite o nome ou ID do produto: "):
    """
    Busca um produto ATIVO por ID (se digitou só números) ou por parte do nome.
    Retorna a linha (id, nome, marca, preco, estoque) ou None se não achou.
    """
    termo = ler_texto(mensagem)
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
        print("Erro: produto não encontrado.")
        return None
    if len(resultados) == 1:
        return resultados[0]

    print("Vários produtos encontrados:")
    for p in resultados:
        print(f"  ID {p[0]} - {p[1]} ({p[2]})")
    id_escolhido = ler_inteiro("Digite o ID do produto desejado: ", 1)
    for p in resultados:
        if p[0] == id_escolhido:
            return p
    print("Erro: ID não está na lista.")
    return None


# =====================================================================
# RECEITAS E DESPESAS
# =====================================================================

def registrar_despesa(conn):
    print("\n--- REGISTRAR DESPESA ---")
    descricao = ler_texto("Descrição: ")
    valor = ler_decimal("Valor: R$ ", permitir_zero=False)
    conn.execute(
        "INSERT INTO despesas (descricao, valor, data) VALUES (?, ?, ?)",
        (descricao, valor, data_agora()))
    conn.commit()
    print("Despesa registrada com sucesso!")


def registrar_receita(conn):
    print("\n--- REGISTRAR RECEITA ---")
    print("Atenção: as vendas já entram automaticamente no faturamento.")
    print("Use esta opção apenas para OUTRAS entradas (não registre vendas aqui,")
    print("senão elas serão contadas duas vezes).")
    descricao = ler_texto("Descrição: ")
    valor = ler_decimal("Valor: R$ ", permitir_zero=False)
    conn.execute(
        "INSERT INTO receitas (descricao, valor, data) VALUES (?, ?, ?)",
        (descricao, valor, data_agora()))
    conn.commit()
    print("Receita registrada com sucesso!")


# =====================================================================
# CÁLCULOS (usam SELECT com SUM e COUNT)
# =====================================================================

def obter_totais(conn):
    """Faz as consultas ao banco e devolve todos os números financeiros."""
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*), COALESCE(SUM(total), 0) FROM vendas")
    qtd_vendas, faturamento = cursor.fetchone()

    cursor.execute("SELECT COALESCE(SUM(valor), 0) FROM receitas")
    receitas_adicionais = cursor.fetchone()[0]

    cursor.execute("SELECT COALESCE(SUM(valor), 0) FROM despesas")
    despesas = cursor.fetchone()[0]

    receitas_totais = round(faturamento + receitas_adicionais, 2)
    lucro = round(receitas_totais - despesas, 2)

    return {
        "qtd_vendas": qtd_vendas,
        "faturamento": round(faturamento, 2),
        "receitas_adicionais": round(receitas_adicionais, 2),
        "receitas_totais": receitas_totais,
        "despesas": round(despesas, 2),
        "lucro": lucro,
        "saldo": lucro,   # pelas regras do projeto, saldo = receitas - despesas
    }


def calcular_faturamento(conn):
    t = obter_totais(conn)
    print("\n--- CALCULAR FATURAMENTO ---")
    print(f"Total de vendas: {t['qtd_vendas']}")
    print(f"Faturamento total: {formatar_moeda(t['faturamento'])}")


def calcular_lucro(conn):
    t = obter_totais(conn)
    print("\n--- CALCULAR LUCRO ---")
    print(f"Receitas: {formatar_moeda(t['receitas_totais'])}")
    print(f"Despesas: {formatar_moeda(t['despesas'])}")
    print(f"Lucro: {formatar_moeda(t['lucro'])}")


def consultar_saldo(conn):
    t = obter_totais(conn)
    print("\n--- CONSULTAR SALDO ---")
    print(f"Total de receitas: {formatar_moeda(t['receitas_totais'])}")
    print(f"Total de despesas: {formatar_moeda(t['despesas'])}")
    print(f"Saldo atual: {formatar_moeda(t['saldo'])}")


def gerar_relatorio(conn):
    t = obter_totais(conn)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM produtos WHERE ativo = 1")
    qtd_produtos = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM clientes")
    qtd_clientes = cursor.fetchone()[0]

    print("\n====== RELATÓRIO FINANCEIRO ======")
    print(f"Produtos cadastrados: {qtd_produtos}")
    print(f"Clientes cadastrados: {qtd_clientes}")
    print(f"Vendas realizadas: {t['qtd_vendas']}")
    print(f"Faturamento: {formatar_moeda(t['faturamento'])}")
    print(f"Receitas: {formatar_moeda(t['receitas_totais'])}")
    print(f"Despesas: {formatar_moeda(t['despesas'])}")
    print(f"Lucro: {formatar_moeda(t['lucro'])}")
    print(f"Saldo financeiro: {formatar_moeda(t['saldo'])}")


# =====================================================================
# SUBMENU
# =====================================================================

def menu_financeiro(conn):
    import sqlite3
    while True:
        print("\n========= RELATÓRIOS E FINANCEIRO =========")
        print("1 - Registrar despesa")
        print("2 - Registrar receita")
        print("3 - Calcular faturamento")
        print("4 - Calcular lucro")
        print("5 - Consultar saldo")
        print("6 - Gerar relatório")
        print("0 - Voltar")
        opcao = input("Escolha uma opção: ").strip()

        try:
            if opcao == "1":
                registrar_despesa(conn)
            elif opcao == "2":
                registrar_receita(conn)
            elif opcao == "3":
                calcular_faturamento(conn)
            elif opcao == "4":
                calcular_lucro(conn)
            elif opcao == "5":
                consultar_saldo(conn)
            elif opcao == "6":
                gerar_relatorio(conn)
            elif opcao == "0":
                break
            else:
                print("Opção inválida! Tente novamente.")
        except sqlite3.Error as erro:
            conn.rollback()
            print(f"Erro no banco de dados: {erro}")
