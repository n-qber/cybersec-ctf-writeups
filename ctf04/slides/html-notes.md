# Roteiro da Apresentação (18 slides)

## Slide 1 — Address Book: Type Confusion em um binário Windows

Bom dia/boa tarde. Vou apresentar o desafio Address Book do ECW 2024. É um caso clássico de Type Confusion em Windows. O objetivo é demonstrar como um erro simples de atribuição em um parser de XML abre caminho para a execução remota de código, mesmo com proteções modernas ativas.

## Slide 2 — O desafio: uma agenda de contatos em C

O programa é uma agenda de contatos escrita em C. Ele gerencia 8 tipos de entradas, como Pessoas, Lojas e Hospitais. Ele aceita comandos via rede e permite importar cadastros através de arquivos XML. O erro está justamente no código que processa esse XML.

## Slide 3 — Um union disfarçado de polimorfismo

Didaticamente, o programa usa um 'Union' para economizar memória. É uma estrutura onde diferentes tipos de dados ocupam o mesmo espaço físico. Para saber quem é quem, o programa olha o campo 'entry_id'. Se o ID for 0x5984, ele trata a memória como Pessoa; se for 0x2975, como Hospital. O perigo é se o ID disser uma coisa, mas a memória contiver outra.

## Slide 4 — Address Book: as 8 entradas possíveis

Aqui vemos as 8 entradas possíveis. Note os tamanhos: uma Pessoa ocupa 0x100 bytes, enquanto um Parque de Diversões ocupa 0x198. Cada tipo tem seu próprio conjunto de funções para imprimir, atualizar e remover. Guardem esses números: 0x100 e 0x198.

## Slide 5 — A confusão de tipos: hospital vs. parque de diversões

Este é o bug: o 'momento zero'. Quando o importador de XML lê um Parque de Diversões, ele aloca o espaço correto (0x198), mas, por um erro de digitação no código, ele grava o ID de Hospital (0x2975). A partir daqui, o programa está em curto-circuito: ele acha que tem um Hospital, mas o que está na memória é um Parque.

## Slide 6 — Plano de ataque em quatro etapas

Nosso plano tem 4 passos. Primeiro: usar a confusão para ler a memória e descobrir onde o binário está (ASLR). Segundo: cercar o objeto confuso com entradas que controlamos (Heap Grooming). Terceiro: desviar a execução do programa para uma tabela de funções nossa. Quarto: executar o comando que lê a flag.

## Slide 7 — Vazando o binário com a própria confusão

Como vazamos o endereço? Pedimos para imprimir o Hospital falso. O programa vai até a memória do Parque e tenta ler o campo 'Prêmios' (Awards) do Hospital. Só que, naquela mesma posição, o Parque guarda o endereço de uma função. O resultado é que o programa 'imprime' para nós o endereço real de onde ele está carregado.

## Slide 8 — Por que o loop de 0x100?

Na prática, a memória (Heap) é dinâmica. Nem sempre o que queremos ler está no lugar certo de primeira. Por isso, o exploit usa um loop de até 0x100 tentativas. Ele cria o Parque falso e verifica: 'O vazamento faz sentido?'. Se não, ele tenta de novo até a vizinhança da memória estar favorável.

## Slide 9 — O print do hospital é um leitor de memória

Olhem como o leitor de memória funciona. O Hospital tem rótulos como 'Cured', 'Dead' e 'Lost'. Ao imprimir, o programa pega os bytes nessas posições. Como estamos em um Parque, esses bytes são, na verdade, ponteiros de memória. O solver pega esses números, faz um deslocamento de bits e reconstrói o endereço real do binário e das entradas vizinhas.

## Slide 10 — LFH: por que o vizinho fica previsível

Para ser previsível, usamos o LFH (Low Fragmentation Heap). O Windows agrupa alocações de tamanhos parecidos. Alocamos 0x28 Pessoas (bloco 0x110) para encher o balde da memória. Quando criamos o Parque (bloco 0x1A0), a chance de ele cair encostado em uma dessas Pessoas é altíssima. É como encher um estacionamento para garantir que o alvo estacione do seu lado.

## Slide 11 — Heap grooming: pulverizando entradas "pessoa"

O 'Grooming' é a preparação da área. Pulverizamos a memória com entradas Pessoa. O objetivo é que, quando o Hospital falso tentar ler campos extras, ele acabe lendo o conteúdo de uma Pessoa que nós escrevemos. Isso nos dá o controle do próximo passo da exploração.

## Slide 12 — Local vs. servidor: como descobrimos os endereços

Um detalhe técnico: no laboratório (local), usamos atalhos como 'ctypes' para achar endereços mais rápido. No servidor remoto, não temos isso. Mas como a base do Windows é estável durante o boot, um endereço que descobrimos uma vez continua valendo. O exploit que vamos rodar funciona igual nos dois cenários.

## Slide 13 — Call arbitrário via manage_fns

Agora o ataque: toda entrada tem um ponteiro para uma tabela de funções chamada 'manage_fns'. Nós atualizamos a nossa Pessoa vizinha para que, quando o Parque confuso olhar para ela, ele ache uma tabela de funções forjada por nós. É um sequestro de fluxo de execução.

## Slide 14 — Do parque ao pivô: quem é quem

Aqui está o 'quem é quem' final. O objeto confuso (Parque com ID de Hospital) chama a função de 'Imprimir XML'. Só que o slot da função aponta para 'police_station_update'. Essa função da polícia tem um bug: ela lê um campo e joga num buffer na pilha sem checar o tamanho. É o nosso trampolim para o comando final.

## Slide 15 — A ROP chain: pop rcx → WinExec

A ROP Chain é a nossa lista de instruções. Como já desviamos o programa para o nosso buffer, agora executamos: 1) Limpa o registrador RCX; 2) Coloca o endereço da string 'cmd.exe /c type flag.txt' nele; 3) Chama a função WinExec. Simples e letal.

## Slide 16 — Payload final: WinExec sobre a flag

O payload final fica assim: um prefixo para passar pela função da polícia, o endereço do gadget de controle da pilha, e a nossa cadeia de comandos. Tudo isso é enviado como se fosse uma atualização de cadastro normal.

## Slide 17 — Resultado: a flag na tela

O resultado é este: o servidor executa o WinExec, o comando 'type flag.txt' roda lá dentro, e a saída é enviada de volta para o nosso socket. Temos a flag e o controle total da aplicação.

## Slide 18 — Como essa classe de bug se evita

Para encerrar, como evitar isso? 1) Nunca confiar em IDs gravados em arquivos externos (XML/JSON) sem validar o tamanho da estrutura. 2) Usar proteções como Control Flow Guard (CFG) do Windows, que teria impedido o desvio para a tabela de funções falsa. Uma única linha errada no parser de XML foi o suficiente para comprometer tudo. Obrigado.
