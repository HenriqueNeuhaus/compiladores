/**
 * Cria o questionário de avaliação do Visualizador de Compiladores no Google Forms
 * e uma planilha do Google ligada a ele, que recebe as respostas.
 *
 * Como usar (cerca de 2 minutos):
 *   1. Acesse https://script.google.com e clique em "Novo projeto".
 *   2. Apague o conteúdo do editor e cole este arquivo inteiro.
 *   3. Clique em Salvar e depois em Executar (função criarQuestionario).
 *   4. Autorize o acesso ao Forms, à Planilhas e ao Drive quando o Google pedir
 *      (em "Google não verificou este app": Avançado > Acessar projeto).
 *   5. Abra "Registro de execução": aparecem o link para responder, o link de edição
 *      e o link da planilha. Os três arquivos também ficam no seu Google Drive.
 *
 * O questionário é anônimo: não coleta e-mail nem pede login.
 * Corresponde ao Apêndice B da Tarefa 4 (docs/plano-de-avaliacao.md).
 */
function criarQuestionario() {
  var form = FormApp.create('Avaliação — Visualizador de Compiladores (análise léxica e sintática)');

  form.setDescription(
    'Este questionário avalia um software educacional de análise léxica e sintática de um subconjunto de Python, ' +
    'desenvolvido na disciplina de Compiladores.\n\n' +
    'A participação é voluntária e anônima e não vale nota. Não pedimos nome, e-mail nem matrícula. ' +
    'As respostas serão apresentadas apenas de forma agregada em um trabalho acadêmico. ' +
    'Você pode parar a qualquer momento.\n\n' +
    'Tempo estimado: 10 minutos (5 de uso do sistema e 5 de respostas).'
  );
  form.setCollectEmail(false);
  form.setLimitOneResponsePerUser(false);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(false);
  form.setProgressBar(true);
  form.setConfirmationMessage('Obrigado! Sua avaliação foi registrada.');
  try { form.setRequireLogin(false); } catch (e) { /* só existe em contas Google Workspace */ }

  form.addCheckboxItem()
    .setTitle('Consentimento')
    .setChoiceValues(['Li as informações acima e concordo em participar.'])
    .setRequired(true);

  // ---------------------------------------------------------------- Roteiro
  form.addSectionHeaderItem()
    .setTitle('Antes de responder: tarefas no sistema')
    .setHelpText(
      'Use o sistema (no notebook do autor ou pelo link que ele indicar) e faça as tarefas:\n' +
      'T1. Carregue o exemplo "Atribuição e expressões aritméticas", clique em Analisar e veja a tabela de tokens.\n' +
      'T2. Digite  r = 2 + 3 * 4 , analise e observe a AST (será perguntado no fim).\n' +
      'T3. Carregue "Erros sintáticos (vários)" e tente corrigir o código usando só as mensagens de erro.\n' +
      'T4. Carregue "Erros léxicos". Por que não aparece árvore sintática?\n' +
      'T5 (opcional). Selecione um nó da AST e peça uma explicação ao assistente de IA.'
    );

  // ---------------------------------------------------------------- Bloco A
  form.addPageBreakItem().setTitle('Perfil (sem dados pessoais)');
  form.addMultipleChoiceItem().setTitle('A1. Curso')
    .setChoiceValues(['Ciência da Computação', 'Inteligência Artificial']).showOtherOption(true);
  form.addMultipleChoiceItem().setTitle('A2. Situação em Compiladores')
    .setChoiceValues(['Estou cursando', 'Já cursei', 'Sou professor(a)']);
  form.addMultipleChoiceItem().setTitle('A3. Dispositivo usado nesta avaliação')
    .setChoiceValues(['Computador', 'Celular', 'Os dois']);
  form.addMultipleChoiceItem().setTitle('A4. Familiaridade com Python')
    .setChoiceValues(['Nenhuma', 'Básica', 'Intermediária', 'Avançada']);

  // ---------------------------------------------------------------- Escala
  var COLUNAS = ['1 — Discordo totalmente', '2 — Discordo', '3 — Neutro', '4 — Concordo',
                 '5 — Concordo totalmente', 'Não usei / não se aplica'];
  function bloco(titulo, ajuda, itens) {
    form.addPageBreakItem().setTitle(titulo).setHelpText(ajuda);
    itens.forEach(function (texto) {
      form.addMultipleChoiceItem().setTitle(texto).setChoiceValues(COLUNAS);
    });
  }
  var AJUDA = 'Escala: 1 = discordo totalmente … 5 = concordo totalmente. ' +
              'Use "Não usei / não se aplica" se não experimentou o recurso.';

  bloco('Usabilidade', AJUDA, [
    'B1. Foi fácil escrever ou escolher um programa e obter a análise.',
    'B2. A interface é intuitiva: encontrei as funções sem precisar de ajuda.',
    'B3. Os textos, rótulos e cores da interface são claros.',
    'B4. Consegui realizar as tarefas T1 a T4.',
    'B5. (Se usou celular) A ferramenta funcionou bem no celular.',
    'B6. (Se tentou) Consegui usar as principais funções só com o teclado.'
  ]);

  bloco('Utilidade para aprender', AJUDA, [
    'C1. A tabela de tokens e o código colorido ajudaram a entender a análise léxica.',
    'C2. Ver os tokens INDENT e DEDENT ajudou a entender como a indentação do Python vira estrutura.',
    'C3. A árvore sintática ajudou a entender a análise sintática.',
    'C4. As mensagens de erro me ajudaram a encontrar e corrigir os erros.',
    'C5. Eu usaria a ferramenta para estudar para a disciplina.',
    'C6. Gostaria de ter usado a ferramenta no início da disciplina.'
  ]);

  bloco('Diferenciais do software', AJUDA, [
    'D1. Ver a AST e a árvore de derivação do mesmo programa ajudou a entender a diferença entre elas.',
    'D2. O passo a passo do parser (entrar em regra, consumir token, construir nó) ajudou a entender como a árvore é construída.',
    'D3. Selecionar um nó e ver o trecho correspondente destacado no código ajudou a relacionar a árvore com o programa.',
    'D4. As mensagens que mostram o que era esperado e citam a regra da gramática ajudaram a entender o erro.',
    'D5. A separação entre erros léxicos e sintáticos (e o aviso de que o parser não foi executado) ficou clara.',
    'D6. (Se usou) As explicações do assistente de IA foram corretas e úteis.',
    'D7. (Se usou) Ficou claro que as explicações da IA podem conter erros e que o resultado oficial é o do compilador.',
    'D8. Analisar um subconjunto de Python, linguagem que já conheço, facilitou o entendimento.'
  ]);

  // ---------------------------------------------------------------- Bloco E
  form.addPageBreakItem().setTitle('Para terminar');
  form.addMultipleChoiceItem()
    .setTitle('E1. (Tarefa T2) Em  r = 2 + 3 * 4 , qual operação fica mais perto da raiz da AST?')
    .setChoiceValues(['Adição (+)', 'Multiplicação (*)', 'As duas no mesmo nível', 'Não sei']);
  form.addParagraphTextItem().setTitle('E2. O que mais ajudou? (opcional)');
  form.addParagraphTextItem().setTitle('E3. O que dificultou ou faltou? (opcional)');
  form.addParagraphTextItem()
    .setTitle('E4. Você encontrou algum resultado que parecia errado? Se sim, descreva o código usado. (opcional)');

  // ---------------------------------------------------------------- Planilha
  var planilha = SpreadsheetApp.create('Respostas — Avaliação do Visualizador de Compiladores');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, planilha.getId());

  var linkResposta = form.getPublishedUrl();
  var linkCurto = linkResposta;
  try { linkCurto = form.shortenFormUrl(linkResposta); } catch (e) { /* mantém o link longo */ }

  Logger.log('Link para responder (compartilhe com a turma): ' + linkCurto);
  Logger.log('Link para editar o formulário: ' + form.getEditUrl());
  Logger.log('Planilha de respostas: ' + planilha.getUrl());
}
