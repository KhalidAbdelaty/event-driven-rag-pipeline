"""
Sample Document Generator
Creates test PDFs for pipeline validation
"""

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.units import inch
import os


def create_sample_pdf(filename: str, title: str, content: str):
    """Creates a simple PDF with title and content"""
    
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18
    )
    
    # Container for elements
    story = []
    styles = getSampleStyleSheet()
    
    # Add title
    title_style = styles['Heading1']
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Add content
    body_style = styles['BodyText']
    for paragraph in content.split('\n\n'):
        story.append(Paragraph(paragraph, body_style))
        story.append(Spacer(1, 0.1*inch))
    
    # Build PDF
    doc.build(story)
    print(f"✅ Created: {filename}")


def generate_sample_documents():
    """Generate 3 sample PDFs for testing"""
    
    output_dir = "../data/source_pdfs"
    os.makedirs(output_dir, exist_ok=True)
    
    # Document 1: Machine Learning Basics
    create_sample_pdf(
        f"{output_dir}/ml_basics.pdf",
        "Introduction to Machine Learning",
        """Machine learning is a subset of artificial intelligence that enables systems to learn and improve from experience without being explicitly programmed. It focuses on the development of computer programs that can access data and use it to learn for themselves.

The process of learning begins with observations or data, such as examples, direct experience, or instruction, in order to look for patterns in data and make better decisions in the future based on the examples that we provide. The primary aim is to allow the computers to learn automatically without human intervention or assistance and adjust actions accordingly.

There are three main types of machine learning: supervised learning, unsupervised learning, and reinforcement learning. Supervised learning uses labeled datasets to train algorithms, unsupervised learning finds hidden patterns in unlabeled data, and reinforcement learning trains models through trial and error using a reward system."""
    )
    
    # Document 2: Deep Learning
    create_sample_pdf(
        f"{output_dir}/deep_learning.pdf",
        "Deep Learning Fundamentals",
        """Deep learning is a subset of machine learning that uses neural networks with multiple layers. These neural networks attempt to simulate the behavior of the human brain, allowing it to learn from large amounts of data.

Neural networks consist of input layers, hidden layers, and output layers. Each layer contains nodes or neurons that process information. The connections between these neurons have weights that are adjusted during training. Deep learning has revolutionized fields like computer vision, natural language processing, and speech recognition.

Popular deep learning architectures include Convolutional Neural Networks (CNNs) for image processing, Recurrent Neural Networks (RNNs) for sequential data, and Transformers for language understanding. These models have achieved remarkable results in tasks that were previously thought to require human-level intelligence."""
    )
    
    # Document 3: Data Science Process
    create_sample_pdf(
        f"{output_dir}/data_science.pdf",
        "The Data Science Process",
        """Data science is an interdisciplinary field that uses scientific methods, processes, algorithms and systems to extract knowledge and insights from structured and unstructured data. The data science process typically involves several key stages.

First, problem definition involves understanding the business question or research goal. Next, data collection gathers relevant information from various sources. Data cleaning and preprocessing prepare the data for analysis by handling missing values, outliers, and inconsistencies.

Exploratory data analysis helps understand patterns and relationships in the data. Feature engineering creates meaningful variables for modeling. Model building and selection involve choosing and training appropriate algorithms. Finally, model evaluation and deployment put the solution into production, followed by monitoring and maintenance to ensure continued effectiveness."""
    )
    
    print(f"\n✅ Generated 3 sample PDFs in {output_dir}/")
    print("🚀 Ready to run Dagster pipeline!")


if __name__ == "__main__":
    # Check if reportlab is installed
    try:
        import reportlab
        generate_sample_documents()
    except ImportError:
        print("❌ reportlab not installed. Install it with:")
        print("   pip install reportlab")
