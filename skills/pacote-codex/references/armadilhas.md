# Armadilhas do lote de imagens (o que já custou rodada)

- **Referência da própria página × referência só de estilo.** Anexar a página de origem como IMAGEM 1
  (image-to-image) funciona em página de texto corrido com poucos números. Em página densa de números
  e rótulos curtos o modelo copia palavras da referência e mantém o separador decimal dela: reprova a
  maioria do lote. Regra: página com muitos números → descrever a página inteira por escrito e anexar
  SÓ uma referência de estilo, de preferência uma página já aprovada na edição alvo, dizendo no prompt
  que a referência mostra outro conteúdo.
- **Separador decimal e letra errada em rótulo pequeno.** O modelo insiste no separador do idioma de
  origem e troca letras em rótulo de 1 a 3 palavras. O PROMPT-CODEX manda conferir por visão, regenerar
  uma vez com um bloco "CORREÇÃO DA TENTATIVA ANTERIOR", e o que sobra vai para `saida/_falhas.txt`.
  A regra do separador decimal do idioma alvo entra explícita no prompt.
- **Referência de baixa resolução** (miniatura de 300 px): avisar no prompt e descrever a peça por
  extenso; o modelo gera em alta a partir da descrição, não da miniatura.
- **Aspas de um caractere.** `"P"` no prompt faz o extrator de segmentos engolir o texto até as aspas
  seguintes. Letra solta vai sem aspas.
- **Heredoc no Bash do Windows** corrompe `\b`, `\d` e `\n`: script de build sempre pelo Write/Edit,
  nunca por heredoc.
- **Peça já pronta entra como anexo**, com "reproduzida fielmente, nunca redesenhada". Descrever uma
  peça que já existe faz o modelo desenhar outra.
- **Dependência antes da peça.** Bônus antes do pacote completo, principal antes do composto: o
  PROMPT-CODEX traz as etapas na ordem e a frase "nunca gere uma peça antes de as imagens que ela
  anexa existirem".
- **Sessão longa cai.** Lotes de ~10 peças por chamada; perto de uma hora a sessão morre em erro de
  compactação remota.
- **O relatório do Codex é indício, não veredito.** A conferência que vale é a do assistente, por
  visão, contra o `.txt` de cada peça.
