# Sistema de Extintores

Sistema desktop para uma pequena empresa de **manutenção de extintores e mangueiras de incêndio**.
Cadastra clientes e equipamentos, registra pedidos (ordens de serviço) e pagamentos, avisa quando
um equipamento está para vencer e gera relatórios em PDF.

Foi feito como projeto de estágio, para **uso interno**, por **uma pessoa**, em **um computador Windows**,
**sem precisar de internet**. Os dados ficam num único arquivo local (SQLite).

> **Privacidade:** este repositório não contém dados reais de clientes. Todos os exemplos, testes e
> imagens usam dados fictícios. O banco de dados, a configuração local e as planilhas ficam fora do
> Git (veja [Segurança e privacidade](#segurança-e-privacidade)).

---

## Sumário

- [Funcionalidades](#funcionalidades)
- [Regras de negócio](#regras-de-negócio)
- [Tecnologias](#tecnologias)
- [Como executar](#como-executar)
- [Atalhos](#atalhos)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Banco de dados](#banco-de-dados)
- [Segurança e privacidade](#segurança-e-privacidade)
- [Backup](#backup)
- [Desempenho](#desempenho)
- [Importação de planilhas](#importação-de-planilhas)
- [Limitações conhecidas](#limitações-conhecidas)
- [Próximos passos](#próximos-passos)
- [Autoria](#autoria)

---

## Funcionalidades

### Acesso

- **Login** com usuário e senha. No primeiro acesso, o sistema pede para criar o usuário e a senha.
- **Código de recuperação** (mostrado uma única vez, de uso único): é como se recupera o acesso se a senha for esquecida.
- Depois de **5 tentativas erradas**, o botão de entrar trava por 30 segundos.
- **Bloquear** (volta para o login sem fechar o programa), **Alterar senha** e **Lembrar meu usuário**.
- **Modo claro ou escuro**, escolhido já na tela de login e lembrado na próxima abertura.
- A janela abre **maximizada**.

### Vencimentos

Painel com a situação dos equipamentos: **vencidos**, **vencem em até 30 dias** e **em dia**, com
filtros e busca por cliente ou número de série. Mostra o telefone do cliente para facilitar o contato.

### Clientes

Cadastro de pessoa física e jurídica: nome, CPF/CNPJ (com máscara e validação), telefone, endereço e
e-mail. Busca, edição e exclusão protegida (não apaga cliente que já tem registros).

### Equipamentos

Extintores e mangueiras de cada cliente, com descrição, capacidade, número de série e data da última
manutenção. O número de série é **único por tipo**, em todos os clientes (veja as regras abaixo).

### Pedidos (OS)

- Cria uma **ordem de serviço** com **vários equipamentos de uma vez**: cliente, data, observação e, para cada item, tipo, serviço (venda, manutenção ou teste), descrição, capacidade, nº de série, última manutenção e valor.
- Os equipamentos são **cadastrados ou atualizados automaticamente** a partir da OS.
- **Valor sugerido por cliente:** o sistema sugere o último preço cobrado daquele cliente para o mesmo produto e serviço.
- A lista é **agrupada por cliente**: cliente > OS > equipamentos, com totais e a **situação do pagamento** de cada OS (sem pagamento, pendente, atrasado ou pago).
- **Editar OS:** corrige data, observação e itens. Os equipamentos que a própria OS cadastrou acompanham a correção.
- **Excluir OS:** desfaz também o que ela cadastrou (equipamentos que ficaram sem uso).

### Pagamentos

- Um pagamento tem itens com **preço individual**: manutenção e teste de mangueira (à mão) e as vendas (que chegam de uma OS).
- **Importar uma OS:** traz os equipamentos e os valores do pedido, com o total.
- Formas de pagamento: dinheiro, PIX, boleto, cartão de débito e cartão de crédito.
- **Situação automática:** pago, pendente ou atrasado (o atraso só sinaliza, sem multa nem juros).
- Marcar como pago, filtros por situação e por forma de pagamento, nº da nota fiscal (opcional).

### Relatórios

Lista com busca, paginação e botões por linha, no estilo de um painel administrativo:

| Tipo             | O que mostra                                                                                     | PDF por linha                        |
| ---------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------ |
| **Clientes**     | Clientes ativos no período, com quantidade de equipamentos, pedidos, pagamentos e total faturado | Pedidos (OS) do cliente              |
| **Faturamento**  | Pagamentos do período, com totais, recebido por forma de pagamento e faturado por serviço        | (PDF da lista)                       |
| **Vencimentos**  | Equipamentos que vencem no período                                                               | (PDF da lista)                       |
| **Equipamentos** | Todos os equipamentos                                                                            | Histórico de serviços do equipamento |

- Períodos prontos (este mês, mês anterior, este ano) ou personalizado.
- **PDF da lista**, **PDF por cliente** e **PDF por equipamento**, além de **Ver** (visualização na tela, com o mesmo conteúdo do PDF).
- **Configurar relatório:** nome, CNPJ, telefone e endereço da empresa que aparecem no alto dos PDFs. Ficam só no computador (`config.json`).
- O PDF é gerado pelo próprio sistema, **sem bibliotecas externas**.

### Backup

Cópia de segurança **manual** e **automática** (ao fechar, no máximo uma por dia, guardando as últimas
30), com verificação de integridade. A pasta de destino é configurável (por exemplo, uma pasta sincronizada).

---

## Regras de negócio

- **Vencimento:** data da última manutenção + **12 meses**. É calculado na hora, nunca gravado.
- **Alerta:** equipamentos que vencem em até **30 dias** aparecem como "vence em breve".
- **Número de série único por tipo, em todos os clientes:** extintor 123 e mangueira 123 podem existir juntos, mas não dois extintores 123 (de nenhuma capacidade).
  - **Venda** de um número que já existe é recusada.
  - **Manutenção** ou **teste** só aceita o número de um equipamento do **próprio cliente**, com a **mesma descrição e capacidade**.
  - A regra vale na OS, no cadastro de equipamentos e no próprio banco (índice único).
- **Venda ou teste/manutenção** atualiza a data de referência do equipamento. A data só avança, nunca volta (exceto ao corrigir uma OS que cadastrou o próprio equipamento).
- **Uma OS tem no máximo um pagamento.** Uma OS com pagamento não pode ser editada nem excluída; exclua o pagamento primeiro.
- Um pagamento ligado a uma OS **não altera as datas dos equipamentos**: quem faz isso é a própria OS.
- **Forma de pagamento sugerida:** a última usada pelo cliente.
- **Cliente ativo** (nos relatórios): quem tem pedido (OS) ou pagamento no período.

---

## Tecnologias

- **Python 3** (desenvolvido com 3.15; recomendado 3.10 ou superior)
- **CustomTkinter** para a interface
- **SQLite** (módulo `sqlite3` do Python) para os dados
- Nenhuma outra dependência: o gerador de PDF e o resto são feitos só com a biblioteca padrão

---

## Como executar

No Windows, no PowerShell, dentro da pasta do projeto:

```powershell
# 1. Criar o ambiente virtual (uma vez)
python -m venv venv

# 2. Ativar o ambiente virtual (toda vez que abrir um terminal novo)
.\venv\Scripts\Activate.ps1

# 3. Instalar as dependências (uma vez)
pip install -r requirements.txt

# 4. Rodar o sistema
python main.py
```

Se o PowerShell bloquear a ativação do ambiente virtual:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Na **primeira vez**, o sistema cria o banco de dados sozinho e pede para criar o usuário e a senha.
Guarde o **código de recuperação** que aparece nessa hora.

---

## Atalhos

| Tecla     | O que faz                                    |
| --------- | -------------------------------------------- |
| **F5**    | Recarrega a tela atual (lê os dados de novo) |
| **F11**   | Alterna entre janela maximizada e tela cheia |
| **Esc**   | Sai da tela cheia                            |
| **Enter** | Confirma (login, adicionar item)             |

---

## Estrutura do projeto

O código é dividido em camadas: **telas** mostram e recebem dados, **regras** decidem, **modelos**
falam com o banco. As telas não têm regra de negócio.

```
sistema-extintores/
├── main.py                  # janela principal, menu e troca de telas
├── requirements.txt         # dependências
├── banco/
│   └── conexao.py           # conexão, criação das tabelas, migrações e índices
├── modelos/                 # acesso ao banco (consultas e gravações)
│   ├── cliente.py
│   ├── equipamento.py
│   ├── ordem_servico.py
│   ├── pagamento.py
│   ├── relatorio.py
│   └── usuario.py
├── regras/                  # lógica do sistema, sem tela e sem SQL
│   ├── acesso.py            # login, primeiro acesso, recuperação de senha
│   ├── senhas.py            # hash de senha e código de recuperação
│   ├── validadores.py       # CPF/CNPJ, telefone, datas, máscaras
│   ├── vencimentos.py       # cálculo de vencimento e situação
│   ├── financeiro.py        # valores, moeda e situação do pagamento
│   ├── relatorios.py        # períodos e resumos dos relatórios
│   ├── documentos.py        # monta o conteúdo dos PDFs e da visualização
│   ├── pdf.py               # gerador de PDF sem bibliotecas externas
│   ├── backup.py            # cópias de segurança
│   └── preferencias.py      # configurações locais (tema, empresa, último usuário)
├── telas/                   # interface (CustomTkinter)
│   ├── estilo.py            # estilo único das tabelas e do modo claro/escuro
│   ├── tela_login.py
│   ├── tela_vencimentos.py
│   ├── tela_clientes.py
│   ├── tela_equipamentos.py
│   ├── tela_os.py           # pedidos (OS) e a janela de nova OS / edição
│   ├── seletor_os.py        # escolha de uma OS dentro do pagamento
│   ├── tela_pagamentos.py
│   ├── tela_relatorios.py
│   └── tela_backup.py
└── assets/                  # ícone do programa (fora do Git)
```

Arquivos criados ao usar o sistema (e **não** versionados): `banco/dados.db` (os dados) e
`config.json` (preferências deste computador).

---

## Banco de dados

SQLite, num único arquivo (`banco/dados.db`). Datas ficam no formato ISO (`aaaa-mm-dd`) no banco e
aparecem como `dd/mm/aaaa` na tela.

| Tabela                         | Para que serve                                                    |
| ------------------------------ | ----------------------------------------------------------------- |
| `cliente`                      | Dados cadastrais                                                  |
| `equipamento`                  | Extintores e mangueiras de cada cliente, com a data de referência |
| `ordem_servico` e `item_os`    | Pedidos e os equipamentos de cada pedido                          |
| `pagamento` e `item_pagamento` | Pagamentos e seus itens, com a ligação opcional a uma OS          |
| `usuario`                      | Usuário de acesso (só o resumo da senha é guardado)               |

O banco **se atualiza sozinho** quando o programa abre: tabelas, colunas novas e índices são criados
por `criar_tabelas()`, sem perder dados de versões anteriores.

---

## Segurança e privacidade

- A senha **nunca é guardada**: só um resumo irreversível (PBKDF2-SHA256 com 600 mil repetições). O mesmo vale para o código de recuperação.
- O login controla **quem usa o programa**, mas **o arquivo do banco não é criptografado**: quem tiver acesso ao arquivo consegue ler os dados. Por isso, recomenda-se **BitLocker** (ou criptografia equivalente) no computador.
- Se a senha e o código de recuperação forem perdidos, o programa não consegue recuperar o acesso. Guarde o código em papel, em lugar seguro.
- O `.gitignore` deixa de fora: `venv/`, `__pycache__/`, `*.db`, `config.json`, `*.xlsx`, `*.xls`, `*.csv`, `dados_reais/` e `assets/`.
- **Nunca** coloque dados reais de clientes no repositório, em issues, prints ou conversas de suporte. Use dados fictícios.
- Mantenha o banco em uma pasta **não sincronizada**; só as cópias de segurança vão para a pasta de nuvem.

---

## Backup

- **Manual:** na tela **Backup**.
- **Automático:** ao fechar o programa, no máximo uma vez por dia, mantendo as últimas 30 cópias.
- Cada cópia usa a API de backup do SQLite e passa por uma verificação de integridade.
- Teste a restauração de vez em quando: uma cópia que nunca foi restaurada é uma cópia que ninguém sabe se funciona.

---

## Desempenho

Pensado para continuar fluido com milhares de registros:

- As telas são **montadas sob demanda** e as demais são preparadas em segundo plano depois do login.
- Uma tela só **recarrega os dados se o banco mudou** desde a última visita.
- Só a tela visível ocupa a janela; ao **mudar o tamanho da janela**, o conteúdo é redesenhado uma única vez, no fim.
- A janela de OS e a lista dos relatórios **reaproveitam** os componentes já criados.
- **Índices** no banco para listas e relatórios.

---

## Importação de planilhas

> **Em preparação.** Hoje a empresa guarda os dados em planilhas (boletos e depósitos, e cadastro de
> clientes). A importação será feita depois de conhecer o formato real, com uma **conferência antes de
> gravar** (mostra o que será criado e o que está com problema).

Informações necessárias para construir a importação:

- Quais colunas existem (nome, CPF/CNPJ, telefone, endereço, e-mail, equipamentos, datas, valores).
- Se os equipamentos de cada cliente estão em abas separadas ou na mesma linha.
- Como estão escritas as datas, os valores e os números de série.
- Se há números de série repetidos ou em branco (o sistema exige número único por tipo).

Para testes e demonstração, use sempre uma **planilha fictícia** no mesmo formato.

---

## Limitações conhecidas

- Uma OS **com pagamento** não pode ser editada; é preciso excluir o pagamento antes.
- O **cliente de uma OS não pode ser trocado**: exclua a OS e crie outra.
- **Trocar o dono** de um equipamento que já tem pagamentos ainda não é bloqueado pelo sistema.
- O banco **não é criptografado** (veja a seção de segurança).
- Um único usuário e um único computador: não há uso simultâneo por várias pessoas.
- O PDF usa a fonte padrão (Helvetica) e a página A4.
- Janelas de novo pagamento e de edição de cliente e equipamento são montadas a cada abertura (ainda não reaproveitadas).

---

## Próximos passos

- [ ] Importação das planilhas existentes
- [ ] Modo demonstração, com dados fictícios
- [ ] Executável para Windows (PyInstaller), com pasta fixa para o banco
- [ ] Manual de uso, com capturas de tela de dados fictícios
- [ ] Criptografia das cópias de segurança
- [ ] Reaproveitar as janelas de pagamento, cliente e equipamento

---

## Autoria

Projeto de estágio desenvolvido por **gMiranda14**, para uso interno da empresa. Sem licença de uso
público definida.
