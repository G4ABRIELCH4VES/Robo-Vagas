package br.com.jobhunter.automation.infrastructure;
import br.com.jobhunter.automation.domain.ResumeDocument;
import org.apache.pdfbox.pdmodel.*;
import org.apache.pdfbox.pdmodel.common.PDRectangle;
import org.apache.pdfbox.pdmodel.font.PDType0Font;
import org.springframework.stereotype.Component;
import java.io.*;
import java.util.List;
@Component
public class PdfResumeRenderer {
    public byte[] render(ResumeDocument r) {
        try (var pdf=new PDDocument(); var output=new ByteArrayOutputStream()) {
            try (var fontData=getClass().getResourceAsStream("/fonts/DejaVuSans.ttf")) {
                if(fontData==null) throw new IllegalStateException("Fonte do currículo ausente.");
                var font=PDType0Font.load(pdf,fontData);
                try (var writer=new Writer(pdf,font)) {
                    writer.line(r.name(),19);
                    writer.line(r.email()+" | "+r.phone()+" | "+r.city(),10);
                    writer.line(r.targetTitle(),12);
                    writer.section("Formação",List.of(r.education()));
                    writer.section("Habilidades",r.skills());
                    writer.section("Qualidades",r.qualities());
                    writer.section("Experiências",r.experiences());
                    writer.section("Projetos",r.projects());
                    writer.section("Certificações",r.certifications());
                }
            }
            pdf.save(output); return output.toByteArray();
        } catch (IOException e) { throw new IllegalStateException("Falha ao gerar PDF.",e); }
    }
    private static class Writer implements AutoCloseable {
        final PDDocument pdf; final PDType0Font font;
        PDPageContentStream stream; float y;
        Writer(PDDocument pdf,PDType0Font font) throws IOException { this.pdf=pdf;this.font=font;page(); }
        void page() throws IOException {
            if(stream!=null) stream.close();
            var page=new PDPage(PDRectangle.A4);pdf.addPage(page);stream=new PDPageContentStream(pdf,page);y=785;
        }
        void section(String title,List<String> values) throws IOException {
            if(values.isEmpty()) return;
            y-=12;
            if(y<90) page();
            line(title,12);
            for(String value:values) line(value,10);
        }
        void line(String text,int size) throws IOException {
            StringBuilder row=new StringBuilder();
            // Character wrapping also handles long URLs and unbroken user text.
            for(int cp : text.replaceAll("[\\p{Cc}\\p{Cf}]"," ").codePoints().toArray()) {
                String character=new String(Character.toChars(cp));
                try { font.getStringWidth(character); } catch (IllegalArgumentException e) { character="?"; }
                if(font.getStringWidth(row.toString()+character)/1000*size>487) {
                    draw(row.toString(),size);row.setLength(0);
                }
                row.append(character);
            }
            if(!row.isEmpty()) draw(row.toString(),size);
            y-=4;
        }
        void draw(String value,int size) throws IOException {
            if(y<54) page();
            stream.beginText();stream.setFont(font,size);stream.newLineAtOffset(54,y);stream.showText(value);stream.endText();y-=size+5;
        }
        public void close() throws IOException { stream.close(); }
    }
}

