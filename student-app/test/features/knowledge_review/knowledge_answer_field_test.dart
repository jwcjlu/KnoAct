import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:student_app/features/knowledge_review/ui/knowledge_page.dart';

void main() {
  testWidgets('choice shows options and reports the selected text', (tester) async {
    String picked = '';
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: 'single_choice',
          options: const ['喜欢', '讨厌'],
          value: '',
          onChanged: (v) => picked = v,
        ),
      ),
    ));
    expect(find.text('喜欢'), findsOneWidget);
    await tester.tap(find.text('喜欢'));
    await tester.pump();
    expect(picked, '喜欢');
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('true false offers two labels', (tester) async {
    String picked = '';
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: 'true_false',
          options: const [],
          value: '',
          onChanged: (v) => picked = v,
        ),
      ),
    ));
    await tester.tap(find.text('对'));
    await tester.pump();
    expect(picked, '对');
  });

  testWidgets('short answer and missing qtype use a text field', (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: '',
          options: const [],
          value: '',
          onChanged: (_) {},
        ),
      ),
    ));
    expect(find.byType(TextField), findsOneWidget);
  });

  testWidgets('short answer shows the stored value when mounted', (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: '',
          options: const [],
          value: '桂花',
          onChanged: (_) {},
        ),
      ),
    ));
    expect(find.text('桂花'), findsOneWidget);
  });
}
