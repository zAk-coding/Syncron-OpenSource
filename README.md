# Syncron — Open Source - 

- version *Alpha* 



Agente de IA open source que roda direto no seu PC. Conversa, pesquisa na web, executa comandos, abre apps e toca músicas por linguagem natural. Simples, transparente e 100% seu.

### Zearch Web

O projeto usa o Zearch Web — minha própria ferramenta de busca — integrada às pesquisas do agente. Quando ele precisa de informação atualizada, consulta o Zearch Web automaticamente. Nada pra configurar: a busca é invisível e funciona sozinha.

## Requisitos

- Python 3.10+
- Conta na Hcompany - https://platform.hcompany.ai/auth/login (grátis) - para rodar o modelo.

## Como rodar

Instale as dependências:

```bash
pip install -r requeriments.txt
```

Depois:

1. Faça login em https://platform.hcompany.ai/auth/login espere ~3 min e copie sua API key.
2. Cole a chave no campo `key` do `General/configs.json`.
3. Execute:

```bash
python main.py
```

Na primeira vez, digite `allow:true` pra dar permissão de acessar seus apps.

## Exemplos

```
Você: toca uma música do eminem
Você: abre o chrome
Você: que horas são no japão?
Você: bloqueie a tela
```

## Licença

Open source. Use, modifique, distribua.
